"""Bandeau de confiance : choix entre le modèle et la règle de référence (spec, section 7).

Le suivi compare, mois cible par mois cible, l'erreur du modèle à celle de la naïve
corrigée de la saisonnalité, à 3 mois, sur les prévisions publiées AVANT l'arrivée des prix.
"""
from collections import defaultdict
from dataclasses import dataclass
from statistics import mean

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from .modeles import Prevision, Prix, Publication

HORIZON_PRINCIPAL = 3
MESSAGE_SUIVI_INSUFFISANT = (
    "Fiabilité récente en cours de mesure. Au premier contrôle (octobre 2026), le modèle a fait "
    "légèrement moins bien que la référence : voir la page Méthode."
)
MESSAGE_REFERENCE = (
    "Le modèle fait moins bien que la règle de référence depuis 3 mois : "
    "la plateforme affiche la référence."
)
MESSAGE_TROP_ANCIEN = (
    "Les derniers prix publiés datent de trop longtemps : aucune prévision n'est affichée."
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


def _un_decimale(x: float) -> str:
    """Nombre au format français, une décimale (virgule)."""
    return f"{x:.1f}".replace(".", ",")


def _message_modele(erreur_modele, erreur_reference, surveillance: bool) -> str:
    texte = "Prévisions du modèle SahelPredict."
    if erreur_modele is not None and erreur_reference is not None:
        texte += (
            f" Erreur moyenne sur les 3 derniers mois : {_un_decimale(erreur_modele)} FCFA/kg"
            f" (référence : {_un_decimale(erreur_reference)})."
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


def avantages_mensuels(bd: Session) -> list[tuple[str, float, float, float]]:
    """(mois cible, avantage, MAE modèle, MAE référence), chronologique.

    Pour chaque mois cible dont des prix réalisés existent, on retient la dernière
    publication « modele » à h = 3 publiée avant le plus ancien ``charge_le`` de ces prix
    (une prévision n'est comptée que si elle précédait réellement les prix). La MAE porte
    sur les couples (marché, céréale) ayant une prévision, une référence et un prix réalisé.
    """
    arrivees = bd.execute(
        select(Prix.mois, func.min(Prix.charge_le)).where(Prix.prix.is_not(None)).group_by(Prix.mois)
    ).all()
    resultats = []
    for mois, arrivee in sorted(arrivees):
        publication_id = bd.execute(
            select(Publication.id)
            .join(Prevision, Prevision.publication_id == Publication.id)
            .where(Publication.methode == "modele", Publication.publiee_le < arrivee,
                   Prevision.horizon == HORIZON_PRINCIPAL, Prevision.mois_cible == mois)
            .order_by(Publication.publiee_le.desc(), Publication.id.desc()).limit(1)
        ).scalar()
        if publication_id is None:
            continue
        lignes = bd.execute(
            select(Prevision.prevision, Prevision.naive_corrigee, Prix.prix)
            .join(Prix, (Prix.market_id == Prevision.market_id) & (Prix.cereale == Prevision.cereale)
                  & (Prix.mois == Prevision.mois_cible))
            .where(Prevision.publication_id == publication_id, Prevision.horizon == HORIZON_PRINCIPAL,
                   Prevision.mois_cible == mois, Prix.prix.is_not(None),
                   Prevision.naive_corrigee.is_not(None))
        ).all()
        if not lignes:
            continue
        mae_m = mean(abs(p - r) for p, _, r in lignes)
        mae_r = mean(abs(n - r) for _, n, r in lignes)
        resultats.append((mois, mae_m - mae_r, mae_m, mae_r))
    return resultats


def etat_reunion(bd: Session, horizon: int | None) -> EtatConfiance:
    """État du bandeau pour une réunion ; horizon ≥ 5 ou ``None`` : aucune prévision affichée."""
    suivi = avantages_mensuels(bd)
    if horizon is None or horizon >= 5:
        return EtatConfiance("donnees_trop_anciennes", "aucune", MESSAGE_TROP_ANCIEN,
                             False, None, None, len(suivi))
    return etat_depuis_avantages([s[1] for s in suivi], [s[2] for s in suivi], [s[3] for s in suivi])
