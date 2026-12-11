"""Surveillance du modèle et vue d'ensemble de l'administration (administrateurs)."""
from fastapi import APIRouter, Depends
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from .. import affichage, libelles, notifications, suivi as service_suivi, surveillance
from ..confiance import NBSP
from ..config import reglages
from ..db import session
from ..modeles import Compte, Publication, Travail
from ..schemas import ApercuSortie, DecompteNotifications, EtatSortie, RapportQualite, SurveillanceSortie
from ..securite import administrateur
from .admin_publications import publications_admin, travail_sortie

routeur = APIRouter(prefix="/admin", dependencies=[Depends(administrateur)])

MESSAGE_COURRIELS = (
    f"Courriels désactivés{NBSP}: aucun serveur d'envoi n'est configuré, aucun courriel ne part (accès, "
    f"réinitialisation, publications). Lien d'accès ou de réinitialisation{NBSP}: "
    "python -m taches.comptes lien COURRIEL."
)


def _bandeau(bd: Session) -> EtatSortie | None:
    etat = affichage.etat_reunion_courante(bd)
    return None if etat is None else EtatSortie.model_validate(etat)


@routeur.get("/surveillance", response_model=SurveillanceSortie)
def surveillance_modele(bd: Session = Depends(session)) -> SurveillanceSortie:
    """Cinq indicateurs (suivi à 3 mois et dernier rapport de qualité) et état courant du bandeau."""
    mois = service_suivi.suivi(bd, 3).mois
    publication_id, rapport = surveillance.dernier_rapport(bd)
    return SurveillanceSortie(
        indicateurs=surveillance.indicateurs(mois, rapport), bandeau=_bandeau(bd),
        mois_reunion=affichage.mois_reunion_courant(),
        rapport=RapportQualite.model_validate(rapport) if rapport is not None else None,
        rapport_publication_id=publication_id, cereales=dict(libelles.CEREALES))


@routeur.get("/apercu", response_model=ApercuSortie)
def apercu(bd: Session = Depends(session)) -> ApercuSortie:
    """Demandes en attente, dernière publication (et ses courriels par statut d'envoi), brouillon,
    travail en cours, état du bandeau et état de l'envoi des courriels."""
    def compter(*conditions) -> int:
        return bd.execute(select(func.count()).select_from(Compte).where(*conditions)).scalar_one()

    def publication(*conditions, ordre):
        derniere = bd.execute(select(Publication).where(*conditions).order_by(*ordre).limit(1)).scalar_one_or_none()
        return publications_admin(bd, [derniere])[0] if derniere is not None else None

    actifs = reglages().courriels_actifs
    en_cours = bd.execute(select(Travail).where(Travail.statut == "en_cours")
                          .order_by(Travail.id.desc()).limit(1)).scalar_one_or_none()
    derniere = publication(Publication.visible(), ordre=(Publication.publiee_le.desc(), Publication.id.desc()))
    sortie = ApercuSortie(
        demandes_en_attente=compter(Compte.statut == "en_attente"),
        suppressions_demandees=compter(Compte.suppression_demandee_le.is_not(None)),
        derniere_publication=derniere,
        notifications_derniere_publication=(
            DecompteNotifications(**notifications.decompte(bd, derniere.id)) if derniere is not None else None),
        brouillon=publication(Publication.statut == "brouillon", ordre=(Publication.id.desc(),)),
        travail_en_cours=travail_sortie(bd, en_cours) if en_cours is not None else None,
        bandeau=_bandeau(bd), mois_reunion=affichage.mois_reunion_courant(),
        courriels_actifs=actifs, message_courriels=None if actifs else MESSAGE_COURRIELS)
    bd.rollback()  # lecture seule : relâche un éventuel verrou d'essai (est_interrompu)
    return sortie
