"""Relecture d'un brouillon de publication : « Publier » et « Abandonner » (étapes 5 et 6).

Seules transitions de statut d'une publication (P9) : ``brouillon → publiee`` (``publier``) et
``brouillon → abandonnee`` (``abandonner``), toutes deux sous le verrou de transaction
``hashtext('sahelpredict:publication')`` et ``SELECT ... FOR UPDATE`` de la publication, avec une seule
validation. Une publication publiée ou abandonnée n'est plus jamais modifiée.
"""
import hashlib
import io
from datetime import datetime, timedelta, timezone

from fastapi import HTTPException
from sqlalchemy import select, text
from sqlalchemy.orm import Session

from . import affichage, libelles, notifications
from .audit import journaliser
from .confiance import NBSP, entier_fr
from .modeles import Publication, Travail

VERROU_PUBLICATION = "sahelpredict:publication"
# P4 : les prix chargés précèdent strictement la publication qui les charge (gel strict du bandeau).
ECART_PUBLICATION = timedelta(milliseconds=1)

MSG_BLOQUANT = f"Contrôles bloquants{NBSP}: publication impossible."
MSG_ACQUITTEMENT = "Cochez la case de prise de connaissance des contrôles à examiner avant de publier."
MSG_PLUS_RECENTE = f"Une publication plus récente a été publiée entre-temps{NBSP}: préparez-en une nouvelle."
MSG_SANS_RAPPORT = (f"Ce brouillon n'a pas de rapport de qualité conservé{NBSP}: publication impossible "
                    "(préparez une nouvelle publication).")
MSG_DONNEES = (f"Les données de travail ont changé depuis la préparation{NBSP}: "
               "préparez une nouvelle publication.")


def message_statut(statut: str) -> str:
    return f"Cette publication n'est plus un brouillon (statut{NBSP}: {libelles.STATUTS_PUBLICATION[statut]})."


def _maintenant() -> datetime:
    return datetime.now(timezone.utc)


def travail_de(bd: Session, publication_id: int) -> Travail | None:
    """Travail de préparation qui a produit la publication (aucun pour une archive ou le lot 1)."""
    return bd.execute(select(Travail).where(Travail.publication_id == publication_id)
                      .order_by(Travail.id.desc()).limit(1)).scalar_one_or_none()


def rapport_de(travail: Travail | None) -> dict | None:
    """Rapport de qualité conservé dans l'étape « controles » du travail (``None`` s'il n'y en a pas)."""
    if travail is None:
        return None
    etape = next((e for e in travail.etapes or [] if e.get("code") == "controles"), None)
    rapport = etape.get("resultat") if etape else None
    return rapport if isinstance(rapport, dict) and "niveau" in rapport else None


def lire_donnees(travail: Travail | None) -> bytes | None:
    """Contenu du CSV préparé du travail, lu une seule fois (empreinte et chargement portent sur les
    mêmes octets) ; ``None`` s'il est absent ou illisible."""
    from taches import preparer_publication  # import local : le module des tâches importe sahelapi

    if travail is None or not travail.dossier:
        return None
    try:
        return (preparer_publication.dossier_du_travail(travail) / preparer_publication.CSV_PREPARE).read_bytes()
    except OSError:
        return None


def motif_refus(bd: Session, publication: Publication, travail: Travail | None, donnees: bytes | None,
                acquittement: bool | None) -> tuple[int, str] | None:
    """(code HTTP, message) qui interdit de publier, ou ``None``. Règle unique de ``publier`` et de la page
    de détail, dans cet ordre : statut, travail ou rapport de qualité absent, contrôles bloquants, prise de
    connaissance (seulement si ``acquittement`` n'est pas ``None``), origine dépassée, données de travail
    modifiées."""
    if publication.statut != "brouillon":
        return 409, message_statut(publication.statut)
    rapport = rapport_de(travail)
    if rapport is None:  # aucun travail, ou contrôles de qualité jamais conservés : rien n'a été vérifié
        return 409, MSG_SANS_RAPPORT
    niveau = rapport["niveau"]
    if niveau == "bloquant":
        return 409, MSG_BLOQUANT
    if acquittement is not None and niveau == "attention" and not acquittement:
        return 422, MSG_ACQUITTEMENT
    dernier = affichage.dernier_mois_publie(bd)
    if dernier is not None and publication.mois_origine <= dernier:
        return 409, MSG_PLUS_RECENTE
    if (donnees is None or publication.empreinte_donnees is None
            or hashlib.sha256(donnees).hexdigest() != publication.empreinte_donnees):
        return 409, MSG_DONNEES
    return None


def _verrouiller(bd: Session, publication_id: int) -> Publication:
    bd.execute(text("SELECT pg_advisory_xact_lock(hashtext(:cle))"), {"cle": VERROU_PUBLICATION})
    publication = bd.execute(
        select(Publication).where(Publication.id == publication_id).with_for_update()
        .execution_options(populate_existing=True)  # relue après l'attente du verrou
    ).scalar_one_or_none()
    if publication is None:
        raise HTTPException(404, "Publication inconnue")
    return publication


def _etapes(travail: Travail | None, **changements: dict) -> None:
    """Met à jour des étapes du travail (nouvelle liste : la colonne JSONB n'est pas suivie en profondeur)."""
    if travail is None:
        return
    travail.etapes = [{**e, **changements[e["code"]]} if e.get("code") in changements else dict(e)
                      for e in travail.etapes or []]


def _accord(n: int, singulier: str, pluriel: str) -> str:
    return f"{entier_fr(n)} {singulier if n < 2 else pluriel}"


def publier(bd: Session, publication_id: int, acteur_id: int, acquittement: bool, ip: str | None) -> Publication:
    """Publie le brouillon : charge ses prix (nouveaux et révisés) dans ``prix``, le passe à « publiee ».

    Refus par ``HTTPException`` (409, ou 422 pour la case non cochée) selon ``motif_refus``. Sinon,
    ``t = maintenant`` : ``fusionner_prix(bd, CSV préparé, t)``, ``publiee_le = t + 1 ms`` (P4),
    ``publiee_par``, étapes « relecture » et « publication » terminées, lignes de ``notifications``
    des comptes abonnés (``notifications.preparer``), entrée ``publication_publiee`` (``details``
    compte ces lignes) ; une seule validation. L'envoi des courriels a lieu après, hors transaction.
    """
    import pandas as pd

    from taches import charger_donnees

    try:
        publication = _verrouiller(bd, publication_id)
        travail = travail_de(bd, publication.id)
        donnees = lire_donnees(travail) if publication.statut == "brouillon" else None
        refus = motif_refus(bd, publication, travail, donnees, acquittement)
        if refus is not None:
            raise HTTPException(*refus)
        prepare = pd.read_csv(io.BytesIO(donnees), dtype={"mois": str})
        t = _maintenant()
        fusion = charger_donnees.fusionner_prix(bd, prepare, t)
        publication.statut = "publiee"
        publication.publiee_le = t + ECART_PUBLICATION
        publication.publiee_par = acteur_id
        nouveaux, revises = fusion.nouveaux, len(fusion.revises)
        fin = publication.publiee_le.isoformat()
        relecture = "Relue par un administrateur."
        if (rapport_de(travail) or {}).get("niveau") == "attention":
            relecture += " Prise de connaissance des contrôles à examiner confirmée."
        _etapes(travail,
                relecture={"statut": "ok", "message": relecture, "fin": fin},
                publication={"statut": "ok", "debut": t.isoformat(), "fin": fin,
                             "message": f"Publiée{NBSP}: {_accord(nouveaux, 'prix nouveau', 'prix nouveaux')}, "
                                        f"{_accord(revises, 'prix révisé', 'prix révisés')}."})
        a_notifier = notifications.preparer(bd, publication)
        journaliser(bd, "publication_publiee", acteur_id=acteur_id, cible=f"publication:{publication.id}",
                    details={"mois_origine": publication.mois_origine, "acquittement": bool(acquittement),
                             "prix_nouveaux": nouveaux, "prix_revises": revises,
                             "notifications": a_notifier}, ip=ip)
        bd.commit()
    except BaseException:
        bd.rollback()
        raise
    return publication


def abandonner(bd: Session, publication_id: int, acteur_id: int, ip: str | None) -> Publication:
    """Abandonne le brouillon (409 s'il n'en est plus un) : aucun prix n'est chargé ; une nouvelle
    préparation devient possible. Étapes « relecture » terminée et « publication » ignorée, entrée
    ``publication_abandonnee`` ; une seule validation."""
    try:
        publication = _verrouiller(bd, publication_id)
        if publication.statut != "brouillon":
            raise HTTPException(409, message_statut(publication.statut))
        publication.statut = "abandonnee"
        publication.abandonnee_le = _maintenant()
        fin = publication.abandonnee_le.isoformat()
        _etapes(travail_de(bd, publication.id),
                relecture={"statut": "ok", "message": "Relue par un administrateur.", "fin": fin},
                publication={"statut": "ignoree", "message": "Abandonnée", "debut": fin, "fin": fin})
        journaliser(bd, "publication_abandonnee", acteur_id=acteur_id, cible=f"publication:{publication.id}",
                    details={"mois_origine": publication.mois_origine}, ip=ip)
        bd.commit()
    except BaseException:
        bd.rollback()
        raise
    return publication
