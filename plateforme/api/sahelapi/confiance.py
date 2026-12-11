"""Bandeau de confiance : choix entre le modèle et la règle de référence (spec, section 7).

Le suivi compare, mois cible par mois cible, l'erreur du modèle à celle de la naïve
corrigée de la saisonnalité, à 3 mois, sur les prévisions publiées AVANT l'arrivée des prix.
"""
from collections import defaultdict
from dataclasses import dataclass
from datetime import datetime
from statistics import mean

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from .modeles import Marche, Prevision, Prix, Publication, RevisionPrix

HORIZON_PRINCIPAL = 3
# Premier mois cible du suivi (spec, section 7) : les prévisions archivées le 03/12/2026 visent
# novembre 2026 à janvier 2027. Le lot final (cibles d'octobre 2026) est une évaluation unique :
# il ne doit jamais entrer dans le bandeau, même si une publication le visait.
DEBUT_SUIVI = "2026-11"
NBSP = "\u00a0"  # espace insécable avant « : ; ! ? % » et avant « FCFA » (typographie française)
NNBSP = "\u202f"  # espace fine insécable : séparateur des milliers
MESSAGE_SUIVI_INSUFFISANT = (
    "Fiabilité récente en cours de mesure. Au premier contrôle (octobre 2026), le modèle a fait "
    f"légèrement moins bien que la référence{NBSP}: voir la page Méthode."
)
MESSAGE_REFERENCE = (
    f"Le modèle fait moins bien que la règle de référence depuis 3 mois{NBSP}: "
    "la plateforme affiche la référence."
)
MESSAGE_TROP_ANCIEN = (
    f"Les derniers prix publiés datent de trop longtemps{NBSP}: aucune prévision n'est affichée."
)


@dataclass
class EtatConfiance:
    etat: str  # modele | reference | suivi_insuffisant | donnees_trop_anciennes
    grandeur: str  # modele | reference | aucune
    message: str
    sous_surveillance: bool
    erreur_modele_3m: float | None
    erreur_reference_3m: float | None
    mois_de_suivi: int
    # Règle d'affichage effective (complétée par etat_reunion) : seuil d'alerte en % et méthode de l'intervalle.
    seuil_alerte_pct: float | None = None
    methode_intervalle: str | None = None


def entier_fr(n: int) -> str:
    """Entier au format français : « 16 920 » avec une espace fine insécable entre les milliers."""
    return f"{int(n):,}".replace(",", NNBSP)


def _un_decimale(x: float) -> str:
    """Nombre au format français, une décimale (virgule)."""
    return f"{x:.1f}".replace(".", ",")


def _message_modele(erreur_modele, erreur_reference, surveillance: bool) -> str:
    texte = "Prévisions du modèle SahelPredict."
    if erreur_modele is not None and erreur_reference is not None:
        texte += (
            f" Erreur moyenne sur les 3 derniers mois{NBSP}: {_un_decimale(erreur_modele)}{NBSP}FCFA/kg"
            f" (référence{NBSP}: {_un_decimale(erreur_reference)})."
        )
    if surveillance:
        texte += " Modèle sous surveillance."
    return texte


def etat_depuis_avantages(
    avantages: list[float],
    maes_modele: list[float] | None = None,
    maes_reference: list[float] | None = None,
) -> EtatConfiance:
    """Machine à états du bandeau, rejouée dans l'ordre chronologique (fonction pure).

    ``avantages`` : MAE du modèle moins MAE de la référence, à 3 mois ; un avantage positif
    signifie que le modèle fait pire. Un avantage exactement nul n'est ni positif ni négatif :
    il interrompt toute série en cours. Départ à l'état « modele » ; 3 avantages positifs
    consécutifs mènent à « reference », puis 3 négatifs consécutifs ramènent à « modele »
    (chaque transition remet les compteurs à zéro). Sous surveillance : le dernier avantage
    est positif (ce qui couvre aussi le cas des deux derniers). Les listes ``maes_*`` (mêmes
    mois que ``avantages``) servent aux erreurs moyennes des 3 derniers mois.
    """
    suivi = len(avantages)
    err_m = err_r = None
    if maes_modele is not None and maes_reference is not None and suivi >= 3:
        err_m, err_r = mean(maes_modele[-3:]), mean(maes_reference[-3:])
    if suivi < 3:
        return EtatConfiance("suivi_insuffisant", "modele", MESSAGE_SUIVI_INSUFFISANT,
                             False, None, None, suivi)
    etat, positifs, negatifs = "modele", 0, 0
    for a in avantages:
        positifs = positifs + 1 if a > 0 else 0
        negatifs = negatifs + 1 if a < 0 else 0
        if etat == "modele" and positifs >= 3:
            etat, positifs, negatifs = "reference", 0, 0
        elif etat == "reference" and negatifs >= 3:
            etat, positifs, negatifs = "modele", 0, 0
    if etat == "reference":
        return EtatConfiance("reference", "reference", MESSAGE_REFERENCE, False, err_m, err_r, suivi)
    surveillance = avantages[-1] > 0
    return EtatConfiance("modele", "modele", _message_modele(err_m, err_r, surveillance),
                         surveillance, err_m, err_r, suivi)


def prix_connus(bd: Session, avant: datetime | None, mois: str | None = None) -> dict[tuple[int, str, str], tuple[float, datetime]]:
    """Prix non nuls tels que connus strictement avant ``avant`` : clé (marché, céréale, mois) -> (prix, chargé le).

    Sans ``avant`` : valeurs courantes. Avec ``avant`` (gel exact, ligne à ligne) : une ligne chargée
    avant ``avant`` garde sa valeur courante (aucune révision n'a pu la suivre) ; sinon on remonte la
    chaîne de ``revisions_prix`` : la valeur valable est l'``ancien_prix`` de la première révision faite
    à ``avant`` ou après, si cet ancien prix avait été chargé avant ``avant`` ; sinon la ligne n'existait
    pas encore (exclue). Règle unique, réutilisée par le bandeau et le suivi. ``mois`` : un seul mois cible,
    sinon tous les mois à partir de ``DEBUT_SUIVI``.
    """
    filtre = Prix.mois == mois if mois else Prix.mois >= DEBUT_SUIVI
    courants = bd.execute(select(Prix.market_id, Prix.cereale, Prix.mois, Prix.prix, Prix.charge_le).where(filtre)).all()
    if avant is None:
        return {(m, c, o): (p, ch) for m, c, o, p, ch in courants if p is not None}
    filtre_rev = RevisionPrix.mois == mois if mois else RevisionPrix.mois >= DEBUT_SUIVI
    premiere: dict[tuple[int, str, str], RevisionPrix] = {}
    for r in bd.execute(select(RevisionPrix).where(filtre_rev, RevisionPrix.revise_le >= avant)
                        .order_by(RevisionPrix.revise_le, RevisionPrix.id)).scalars():
        premiere.setdefault((r.market_id, r.cereale, r.mois), r)
    connus = {}
    for m, c, o, p, ch in courants:
        cle = (m, c, o)
        if ch < avant:
            valeur = (p, ch)
        elif cle in premiere and premiere[cle].ancien_charge_le < avant:
            valeur = (premiere[cle].ancien_prix, premiere[cle].ancien_charge_le)
        else:
            continue
        if valeur[0] is not None:
            connus[cle] = valeur
    return connus


def arrivees_des_mois(bd: Session, avant: datetime | None = None) -> list[tuple[str, datetime]]:
    """(mois cible, arrivée) des mois suivis. L'arrivée d'un mois est sa PREMIÈRE arrivée : le plus ancien
    ``charge_le`` de ses prix non nuls, en comptant aussi le ``ancien_charge_le`` de ses révisions (une
    révision remplace ``charge_le`` mais ne retarde pas l'arrivée du mois). Une publication faite après
    la première arrivée ne compte donc jamais comme prévision de ce mois, même si tous ses prix sont
    révisés ensuite. Seuls comptent les mois à partir de ``DEBUT_SUIVI`` et, si ``avant`` est donné, les
    prix connus strictement avant cette date. Règle commune au bandeau, au suivi et aux prévisions passées.
    """
    arrivees: dict[str, datetime] = {}
    for (_, _, o), (_, ch) in prix_connus(bd, avant).items():
        arrivees[o] = min(ch, arrivees.get(o, ch))
    anciennes = select(RevisionPrix.mois, func.min(RevisionPrix.ancien_charge_le)).where(
        RevisionPrix.ancien_prix.is_not(None), RevisionPrix.mois >= DEBUT_SUIVI)
    if avant is not None:
        anciennes = anciennes.where(RevisionPrix.ancien_charge_le < avant)
    for o, ch in bd.execute(anciennes.group_by(RevisionPrix.mois)).all():
        arrivees[o] = min(ch, arrivees.get(o, ch))
    return sorted(arrivees.items())


@dataclass
class LigneSuivie:
    """Une prévision publiée avant l'arrivée des prix, avec le prix réalisé (valeur courante) et sa date de chargement."""
    market_id: int
    region: str
    cereale: str
    prevision: float
    naive_corrigee: float | None
    borne_basse: float | None
    borne_haute: float | None
    alerte: bool | None
    dernier_prix: float
    realise: float
    charge_le: datetime


def publication_suivie(bd: Session, mois: str, arrivee: datetime, horizon: int) -> int | None:
    """Dernière publication « modele » publiée à cet ``horizon``, visant ``mois``, publiée strictement
    avant ``arrivee`` : une prévision n'est comptée que si elle précédait réellement les prix."""
    return bd.execute(
        select(Publication.id)
        .join(Prevision, Prevision.publication_id == Publication.id)
        .where(Publication.methode == "modele", Publication.visible(), Publication.publiee_le < arrivee,
               Prevision.horizon == horizon, Prevision.mois_cible == mois)
        .order_by(Publication.publiee_le.desc(), Publication.id.desc()).limit(1)
    ).scalar()


def lignes_suivies(bd: Session, publication_id: int, mois: str, horizon: int,
                   avant: datetime | None = None) -> list[LigneSuivie]:
    """Prévisions de la publication pour ``mois`` à ``horizon`` ayant un prix réalisé non nul.

    ``avant`` : seuls comptent les prix connus strictement avant cette date, avec leur valeur d'alors
    (gel exact, ligne à ligne : voir ``prix_connus``).
    """
    connus = prix_connus(bd, avant, mois)
    requete = (
        select(Prevision, Marche.region)
        .join(Marche, Marche.market_id == Prevision.market_id)
        .where(Prevision.publication_id == publication_id, Prevision.horizon == horizon,
               Prevision.mois_cible == mois)
        .order_by(Prevision.market_id, Prevision.cereale)
    )
    return [
        LigneSuivie(p.market_id, region, p.cereale, p.prevision, p.naive_corrigee, p.borne_basse,
                    p.borne_haute, p.alerte, p.dernier_prix, *connus[(p.market_id, p.cereale, mois)])
        for p, region in bd.execute(requete).all() if (p.market_id, p.cereale, mois) in connus
    ]


def avantages_mensuels(bd: Session, avant: datetime | None = None) -> list[tuple[str, float, float, float]]:
    """(mois cible, avantage, MAE modèle, MAE référence), chronologique.

    Pour chaque mois cible suivi (``arrivees_des_mois``), on retient la dernière publication
    « modele » à h = 3 publiée avant l'arrivée de ses prix (``publication_suivie``). La MAE porte sur
    les couples (marché, céréale) ayant une prévision, une référence et un prix réalisé
    (``lignes_suivies``). ``avant`` : date de la publication de la réunion ; seuls comptent les prix
    chargés avant elle, ligne à ligne, pour que le bandeau d'une réunion passée reste celui de sa publication.
    """
    resultats = []
    for mois, arrivee in arrivees_des_mois(bd, avant):
        publication_id = publication_suivie(bd, mois, arrivee, HORIZON_PRINCIPAL)
        if publication_id is None:
            continue
        lignes = [l for l in lignes_suivies(bd, publication_id, mois, HORIZON_PRINCIPAL, avant)
                  if l.naive_corrigee is not None]
        if not lignes:
            continue
        mae_m = mean(abs(l.prevision - l.realise) for l in lignes)
        mae_r = mean(abs(l.naive_corrigee - l.realise) for l in lignes)
        resultats.append((mois, mae_m - mae_r, mae_m, mae_r))
    return resultats


def _pourcentage(fraction: float) -> float:
    return round(100 * fraction, 1)


def regle_affichage(grandeur: str, horizon: int) -> tuple[float | None, str | None]:
    """(seuil d'alerte en %, méthode de l'intervalle) effectivement appliqués à la grandeur affichée.

    Mode modèle : seuils de ``modeles/fiche_modele.json`` ; mode référence : calibration versionnée
    de la naïve corrigée (``plateforme/donnees/reference_calibration.json``). Valeurs lues, jamais recalculées.
    """
    from . import affichage  # import local : affichage importe ce module

    cle = f"h{horizon}"
    if grandeur == "modele":
        seuils = affichage.lire_fiche_modele()["alerte"]["seuils"]
        return (_pourcentage(seuils.get(cle, seuils["h3"])),
                f"quantiles à 10{NBSP}% et 90{NBSP}% des erreurs de validation du modèle, par céréale")
    if grandeur == "reference":
        calibration = affichage.lire_calibration()
        return (_pourcentage((calibration.get(cle) or calibration["h3"])["seuil"]),
                f"quantiles à 10{NBSP}% et 90{NBSP}% des erreurs de validation de la naïve corrigée, par céréale")
    return None, None


def etat_reunion(bd: Session, horizon: int | None, avant: datetime | None = None) -> EtatConfiance:
    """État du bandeau pour une réunion ; horizon ≥ 5 ou ``None`` : aucune prévision affichée.

    ``avant`` : date de publication des prévisions de la réunion ; seuls les mois de suivi arrivés
    avant elle comptent (le bandeau d'une réunion passée ne change plus).
    """
    suivi = avantages_mensuels(bd, avant)
    if horizon is None or horizon >= 5:
        return EtatConfiance("donnees_trop_anciennes", "aucune", MESSAGE_TROP_ANCIEN,
                             False, None, None, len(suivi))
    etat = etat_depuis_avantages([s[1] for s in suivi], [s[2] for s in suivi], [s[3] for s in suivi])
    etat.seuil_alerte_pct, etat.methode_intervalle = regle_affichage(etat.grandeur, horizon)
    return etat
