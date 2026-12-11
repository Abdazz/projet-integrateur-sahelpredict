"""Courriel envoyé à chaque publication aux comptes qui l'ont demandé (lot 3, décisions 3 à 7).

Trois temps :

1. ``preparer`` : dans la transaction de « Publier » (avant sa validation unique), une ligne
   ``en_attente`` par compte actif dont la préférence est vraie, sauf si la réunion servie est en
   état « données trop anciennes ».
2. ``envoyer_en_attente`` : après la validation (tâche de fond de la route, ou
   ``python -m taches.envoyer_notifications``), chaque ligne est verrouillée par
   ``SELECT ... FOR UPDATE SKIP LOCKED`` et validée seule ; deux envois simultanés ne prennent jamais
   la même ligne. Une panne d'envoi n'atteint jamais la publication : la ligne passe à ``echec``
   (3 tentatives au plus, une par passage).
3. ``contenu`` : texte du courriel, calculé à l'envoi avec la grille de la réunion
   (``affichage._reunion`` et ``affichage.lignes``) : grandeur affichée, bandeau et règle d'alerte de
   la plateforme. Le courriel ne paraît jamais plus sûr que la page.

Ni le contenu d'un courriel ni un jeton de désabonnement ne sont journalisés ou stockés ; seul le
haché SHA-256 du jeton est conservé (``notifications.hash_jeton``).

Garde-fou de configuration (``courriel.controler_adresses``, appliqué à tout courriel) : si le serveur
SMTP n'est pas local (``localhost``, ``127.0.0.1``, ``::1``, ``mailpit``) alors que l'adresse web
(``url_web`` ou ``origine_web``) l'est, aucun courriel ne part (de vrais abonnés recevraient des liens
inutilisables) : les lignes restent à traiter et le bilan le dit. Sans serveur SMTP configuré
(``courriels_actifs`` faux), aucune ligne n'est préparée et l'envoi est refusé (``CourrielsDesactives``).

Remise « au moins une fois » : si le processus s'arrête, ou si la validation échoue, après que le
serveur SMTP a accepté le courriel, la ligne reste à traiter et un passage suivant renvoie le courriel
avec un nouveau jeton ; le lien du premier courriel répond alors « Lien invalide ou expiré. ».
"""
import logging
import secrets
from dataclasses import dataclass
from datetime import datetime, timezone

from sqlalchemy import and_, case, func, literal, or_, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from . import affichage, courriel, libelles
from .confiance import NBSP, entier_fr
from .config import reglages
from .courriel import HOTES_SMTP_LOCAUX, HOTES_WEB_LOCAUX, AdresseWebLocale, CourrielsDesactives  # noqa: F401 (réexportés)
from .exports.contexte import de_mois, nombre_fr, variation_fr
from .modeles import CEREALES, Compte, Favori, Notification, Publication
from .securite import empreinte

journal = logging.getLogger(__name__)

TENTATIVES_MAX = 3
MSG_REMPLACEE = "Publication remplacée avant l'envoi."
MSG_TROP_ANCIEN = "Données trop anciennes à l'envoi."
MSG_COMPTE = "Compte inactif ou notifications désactivées avant l'envoi."
MSG_DESABONNEMENT = ("Vous ne recevrez plus de courriel à chaque publication. "
                     "Vous pouvez les réactiver depuis la page Compte.")
MSG_LIEN_INVALIDE = "Lien invalide ou expiré."
AVERTISSEMENT = "L'outil éclaire la décision, il ne la prend pas."
SOURCE = f"Données{NBSP}: PAM (WFP), licence CC BY-IGO"
# Honnêteté (décision 6) : le courriel ne montre que la variation ; la page donne l'intervalle.
INTERVALLE = f"Chaque prévision est affichée sur la plateforme avec son intervalle à 80{NBSP}%."


@dataclass
class BilanEnvoi:
    envoyees: int = 0
    echecs: int = 0
    ignorees: int = 0
    # Type de l'erreur de configuration qui a empêché tout envoi (lignes laissées à traiter), sinon None.
    refus: str | None = None


def controler_configuration() -> None:
    """Lève ``CourrielsDesactives`` si aucun serveur SMTP n'est configuré, puis ``AdresseWebLocale`` si le
    serveur SMTP n'est pas local et que ``url_web`` ou ``origine_web`` désigne la machine locale
    (``courriel.controler_adresses``, appliqué aussi à chaque courriel)."""
    if not reglages().courriels_actifs:
        raise CourrielsDesactives("Aucun serveur SMTP configuré.")
    courriel.controler_adresses()


def regler_preference(compte: Compte, active: bool) -> None:
    """Préférence « courriel à chaque publication » et preuve du consentement (loi n° 037-2026/ALP).

    L'activation (passage de faux à vrai) date ``notifications_activees_le`` (UTC) ; une nouvelle demande
    d'activation garde la date d'origine ; la désactivation (page Compte ou désabonnement) l'efface. Rien
    n'est journalisé. Ne valide pas.
    """
    if active and not compte.notifications_publication:
        compte.notifications_activees_le = datetime.now(timezone.utc)
    elif not active:
        compte.notifications_activees_le = None
    compte.notifications_publication = active


def mois_reunion_de(publication: Publication) -> str:
    """Réunion servie par une publication : origine + 2 (horizon 3 : cible = réunion + 1)."""
    return affichage.mois_depuis_indice(affichage.indice_mois(publication.mois_origine) + 2)


def preparer(bd: Session, publication: Publication) -> int:
    """Crée (sans valider) une ligne ``en_attente`` par compte actif abonné ; renvoie leur nombre.

    Aucune ligne si les courriels sont désactivés (aucun serveur SMTP configuré : rien ne partirait), si
    la réunion servie est en état « données trop anciennes », ou si elle n'est pas servie par cette
    publication (rien à annoncer). Appelée par ``publications.publier`` avant sa validation unique : la
    publication et ses lignes sont validées ensemble, ou pas du tout.
    """
    if not reglages().courriels_actifs:
        return 0
    servie, _, etat = affichage._reunion(bd, mois_reunion_de(publication))
    if servie is None or servie.id != publication.id or etat is None or etat.etat == "donnees_trop_anciennes":
        return 0
    abonnes = select(literal(publication.id), Compte.id).where(
        Compte.statut == "actif", Compte.notifications_publication.is_(True))
    creees = bd.execute(
        insert(Notification).from_select(["publication_id", "compte_id"], abonnes)
        .on_conflict_do_nothing().returning(Notification.id)
    ).all()
    return len(creees)


def _accord(n: int, singulier: str, pluriel: str) -> str:
    return singulier if n < 2 else pluriel


def _ligne_risque(l) -> str:
    variation = f"{variation_fr(l.variation_pct)} prévu" if l.variation_pct is not None else "risque de hausse"
    return (f"- {l.marche} ({libelles.libelle_region(l.region)}), {libelles.libelle_cereale(l.cereale)}"
            f"{NBSP}: {variation} à {l.horizon} mois")


def _sur_vos_marches(m: int) -> str:
    """« sur votre marché suivi », « sur vos 3 marchés suivis » (même formulation que l'accueil)."""
    return "sur votre marché suivi" if m == 1 else f"sur vos {entier_fr(m)} marchés suivis"


def _paragraphe_risques(bd: Session, compte: Compte, grille: list) -> str:
    """Risques de hausse des marchés suivis (triés par variation décroissante), ou décompte global."""
    suivis = set(bd.execute(select(Favori.market_id).where(Favori.compte_id == compte.id)).scalars())
    if not suivis:
        n = sum(1 for l in grille if l.alerte)
        debut = ("Aucun risque de hausse" if n == 0
                 else f"{entier_fr(n)} {_accord(n, 'risque', 'risques')} de hausse")
        return (f"{debut} sur l'ensemble des marchés. "
                "Suivez des marchés depuis leur fiche pour en recevoir le détail.")
    risques = sorted(
        (l for l in grille if l.alerte and l.market_id in suivis),
        key=lambda l: (-(l.variation_pct if l.variation_pct is not None else float("-inf")),
                       l.marche, CEREALES.index(l.cereale)))
    if not risques:
        return f"Aucun risque de hausse {_sur_vos_marches(len(suivis))}."
    entete = (f"{entier_fr(len(risques))} {_accord(len(risques), 'risque', 'risques')} de hausse "
              f"{_sur_vos_marches(len(suivis))}{NBSP}:")
    return "\n".join([entete, *(_ligne_risque(l) for l in risques)])


def contenu(bd: Session, publication: Publication, compte: Compte, jeton: str, *,
            reunion: tuple | None = None) -> tuple[str, str]:
    """(sujet, texte) du courriel de ``publication`` pour ``compte`` ; aucun effet de bord.

    Grille et bandeau de la réunion servie, tels que la page les montre au compte
    (``affichage._reunion`` puis ``affichage.lignes``). ``reunion`` : résultat de ``_reunion`` déjà
    calculé pour cette réunion (évite de le recalculer à chaque destinataire).
    """
    mois = mois_reunion_de(publication)
    servie, h, etat = reunion if reunion is not None else affichage._reunion(bd, mois)
    grille = affichage.lignes(bd, mois, compte.id, etat) if servie is not None and etat is not None else []
    url = reglages().url_web
    # Dernier mois publié de la publication elle-même (son origine, comme l'accueil) : une relance faite
    # après le chargement de prix plus récents annonce toujours les prix d'où viennent ces prévisions.
    dernier = publication.mois_origine

    sujet = f"SahelPredict{NBSP}: prévisions publiées pour la réunion {de_mois(mois)}"
    parties = [f"Bonjour {compte.nom},"]
    presentation = f"Les prévisions de SahelPredict pour la réunion {de_mois(mois)} sont publiées."
    if h is not None:
        presentation += (f"\nPrévisions à {h} mois, à partir des prix {de_mois(dernier)} "
                         "(dernier mois publié).")
    parties.append(presentation)
    if etat is not None:
        bandeau = etat.message
        if etat.seuil_alerte_pct is not None:
            bandeau += (f"\nRisque de hausse{NBSP}: hausse prévue de plus de "
                        f"{nombre_fr(etat.seuil_alerte_pct, 1)}{NBSP}%.")
        parties.append(bandeau)
        if etat.grandeur != "aucune":
            parties += [_paragraphe_risques(bd, compte, grille), INTERVALLE]
    parties += [
        f"Consulter la réunion{NBSP}: {url}/?reunion={mois}",
        f"{AVERTISSEMENT}\n{SOURCE}",
        f"Ne plus recevoir ces courriels{NBSP}: {lien_desabonnement(jeton)}",
        "L'équipe SahelPredict",
    ]
    return sujet, "\n\n".join(parties) + "\n"


def lien_desabonnement(jeton: str) -> str:
    return f"{reglages().url_web}/desabonnement?jeton={jeton}"


def _prochaine(bd: Session, deja: set[int]) -> Notification | None:
    """Ligne à traiter suivante, verrouillée ; les lignes verrouillées ailleurs sont sautées."""
    requete = (
        select(Notification)
        .where(or_(Notification.statut == "en_attente",
                   and_(Notification.statut == "echec", Notification.tentatives < TENTATIVES_MAX)))
        .order_by(Notification.id).limit(1)
        .with_for_update(skip_locked=True)
        .execution_options(populate_existing=True)
    )
    if deja:
        requete = requete.where(Notification.id.not_in(deja))
    return bd.execute(requete).scalar_one_or_none()


def _traiter(bd: Session, ligne: Notification, reunions: dict) -> str:
    """Traite une ligne verrouillée (sans valider) ; renvoie son nouveau statut."""
    compte = bd.execute(select(Compte).where(Compte.id == ligne.compte_id)
                        .execution_options(populate_existing=True)).scalar_one_or_none()
    if compte is None or compte.statut != "actif" or not compte.notifications_publication:
        ligne.statut, ligne.erreur = "ignoree", MSG_COMPTE
        return "ignoree"
    publication = bd.get(Publication, ligne.publication_id)
    mois = mois_reunion_de(publication)
    servie = affichage.publication_de_reunion(bd, mois)  # relue pour chaque ligne
    if servie is None or servie.id != publication.id:
        ligne.statut, ligne.erreur = "ignoree", MSG_REMPLACEE
        return "ignoree"
    if publication.id not in reunions:  # bandeau et horizon : calculés une fois par publication et par passage
        reunions[publication.id] = affichage._reunion(bd, mois)
    reunion = reunions[publication.id]
    if reunion[0] is None:  # _reunion ne rend aucune publication si les données sont trop anciennes (h ≥ 5)
        ligne.statut, ligne.erreur = "ignoree", MSG_TROP_ANCIEN
        return "ignoree"
    try:
        # Point de sauvegarde : en cas d'échec, seul le jeton est annulé ; le verrou de la ligne reste.
        with bd.begin_nested():
            jeton = secrets.token_urlsafe(32)
            ligne.hash_jeton = empreinte(jeton)
            bd.flush()
            sujet, texte = contenu(bd, publication, compte, jeton, reunion=reunion)
            # En-tête de désabonnement (RFC 2369), même lien que dans le texte ; pas de désabonnement en un
            # clic (RFC 8058) : la page demande toujours une confirmation (POST).
            courriel.envoyer(compte.courriel, sujet, texte,
                             entetes={"List-Unsubscribe": f"<{lien_desabonnement(jeton)}>"})
    except Exception as e:  # noqa: BLE001 : toute panne d'envoi est consignée sur la ligne, jamais propagée
        journal.warning("Échec d'envoi d'une notification (%s)", type(e).__name__)
        ligne.statut, ligne.tentatives, ligne.erreur = "echec", ligne.tentatives + 1, type(e).__name__[:100]
        ligne.hash_jeton = None
        return "echec"
    ligne.statut, ligne.envoyee_le, ligne.erreur = "envoyee", datetime.now(timezone.utc), None
    return "envoyee"


def envoyer_en_attente(bd: Session, limite: int = 200) -> BilanEnvoi:
    """Envoie les lignes ``en_attente`` et ``echec`` (moins de 3 tentatives), une validation par ligne.

    Chaque ligne est tentée au plus une fois par appel. Le statut du compte et la publication servie
    sont relus à l'envoi : un compte inactif ou désabonné, ou une publication remplacée entre-temps,
    donne ``ignoree``. Une exception d'envoi donne ``echec`` (``tentatives + 1``, ``erreur`` = nom du
    type) ; elle n'est jamais propagée. Configuration refusée (``controler_configuration``) : aucune
    ligne n'est touchée, le type de l'erreur est rendu dans ``BilanEnvoi.refus`` et journalisé (simple
    information pour ``CourrielsDesactives``, état normal tant que le serveur SMTP n'est pas configuré).
    """
    try:
        controler_configuration()
    except CourrielsDesactives as e:
        journal.info("Courriels de publication non envoyés (%s)", type(e).__name__)
        return BilanEnvoi(refus=type(e).__name__)
    except AdresseWebLocale as e:
        journal.error("Envoi des courriels de publication refusé (%s)", type(e).__name__)
        return BilanEnvoi(refus=type(e).__name__)
    bilan = BilanEnvoi()
    deja: set[int] = set()
    reunions: dict[int, tuple] = {}
    while len(deja) < limite:
        try:
            ligne = _prochaine(bd, deja)
            if ligne is None:
                break
            deja.add(ligne.id)
            statut = _traiter(bd, ligne, reunions)
            bd.commit()
        except BaseException:
            bd.rollback()
            raise
        if statut == "envoyee":
            bilan.envoyees += 1
        elif statut == "echec":
            bilan.echecs += 1
        else:
            bilan.ignorees += 1
    return bilan


def envoyer_apres_publication() -> None:
    """Tâche de fond de « Publier » : nouvelle session, aucune exception propagée (type seul journalisé)."""
    from . import db  # import à l'appel : la fabrique de sessions lit la configuration

    try:
        with db.SessionLocal() as bd:
            envoyer_en_attente(bd)
    except Exception as e:  # noqa: BLE001 : la publication est déjà validée ; la relance reste possible
        journal.warning("Envoi des notifications interrompu (%s)", type(e).__name__)


def desabonner(bd: Session, jeton: str) -> bool:
    """Passe la préférence du compte du jeton à faux (idempotent) et valide ; faux si le jeton est inconnu."""
    compte_id = bd.execute(select(Notification.compte_id)
                           .where(Notification.hash_jeton == empreinte(jeton))).scalar_one_or_none()
    if compte_id is None:
        bd.rollback()
        return False
    regler_preference(bd.get(Compte, compte_id), False)
    bd.commit()
    return True


def decompte(bd: Session, publication_id: int) -> dict:
    """Lignes d'une publication par statut, nombre de lignes relançables (en attente, ou en échec à moins
    de 3 tentatives) et libellés des statuts (vue d'ensemble de l'administration)."""
    relancable = or_(Notification.statut == "en_attente",
                     and_(Notification.statut == "echec", Notification.tentatives < TENTATIVES_MAX))
    lignes = bd.execute(
        select(Notification.statut, func.count(), func.sum(case((relancable, 1), else_=0)))
        .where(Notification.publication_id == publication_id).group_by(Notification.statut)).all()
    par_statut = {statut: n for statut, n, _ in lignes}
    return {"envoyees": par_statut.get("envoyee", 0), "en_attente": par_statut.get("en_attente", 0),
            "echec": par_statut.get("echec", 0), "ignorees": par_statut.get("ignoree", 0),
            "relancables": sum(int(r) for _, _, r in lignes), "libelles": dict(libelles.DECOMPTE_NOTIFICATIONS)}
