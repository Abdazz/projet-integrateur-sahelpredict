"""Publications mensuelles (administrateurs) : lancement d'une préparation, suivi du travail, liste,
détail avec aperçu des prévisions, « Publier » et « Abandonner »."""
import shutil
import tempfile
from pathlib import Path
from typing import Annotated

from fastapi import APIRouter, BackgroundTasks, Depends, File, HTTPException, UploadFile
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from .. import affichage, notifications, publications
from ..confiance import NBSP
from ..db import session
from ..modeles import Compte, Publication, Travail
from ..schemas import (
    EtapeSortie, PublicationAdmin, PublicationDetail, PublierEntree, RapportQualite, TravailSortie,
)
from ..securite import adresse_ip, administrateur

TAILLE_MAX = 50 * 1024 * 1024  # octets : fichier du PAM déposé (50 Mo au plus)
MORCEAU = 1024 * 1024
MSG_TROP_VOLUMINEUX = "Fichier trop volumineux (50 Mo au plus)."
DESCRIPTION_FICHIER = (f"Fichier des prix du PAM (CSV, 50 Mo au plus){NBSP}; sans fichier{NBSP}: "
                       "téléchargement depuis HDX.")

routeur = APIRouter(prefix="/admin", dependencies=[Depends(administrateur)])


def _taches():
    """Module des tâches, importé à l'appel (il importe lui-même sahelapi)."""
    from taches import preparer_publication

    return preparer_publication


def _libelle_compte(compte: Compte | None) -> str:
    return "système" if compte is None else f"{compte.nom} ({compte.courriel})"


def _comptes(bd: Session, ids) -> dict[int, Compte]:
    ids = {i for i in ids if i is not None}
    if not ids:
        return {}
    return {c.id: c for c in bd.execute(select(Compte).where(Compte.id.in_(ids))).scalars()}


def travail_sortie(bd: Session, travail: Travail) -> TravailSortie:
    """Travail tel qu'il est montré ; un travail interrompu (``est_interrompu``) est montré en échec,
    avec l'étape en cours en échec, sans que la base soit modifiée."""
    pp = _taches()
    interrompu = pp.est_interrompu(bd, travail)
    etapes = pp.etapes_interrompues(travail.etapes, None) if interrompu else (travail.etapes or [])
    return TravailSortie(
        id=travail.id, statut="echec" if interrompu else travail.statut, interrompu=interrompu,
        source=travail.source, debut=travail.debut, fin=travail.fin,
        cree_par_libelle=_libelle_compte(bd.get(Compte, travail.cree_par) if travail.cree_par else None),
        publication_id=travail.publication_id,
        etapes=[EtapeSortie(code=e["code"], statut=e["statut"], message=e.get("message"),
                            debut=e.get("debut"), fin=e.get("fin")) for e in etapes],
    )


def publications_admin(bd: Session, pubs: list[Publication]) -> list[PublicationAdmin]:
    comptes = _comptes(bd, [p.auteur_id for p in pubs] + [p.publiee_par for p in pubs])
    travaux = dict(bd.execute(
        select(Travail.publication_id, func.max(Travail.id))
        .where(Travail.publication_id.in_([p.id for p in pubs])).group_by(Travail.publication_id)
    ).all()) if pubs else {}
    return [
        PublicationAdmin(
            id=p.id, statut=p.statut, source=p.source, methode=p.methode, mois_origine=p.mois_origine,
            cree_le=p.cree_le, publiee_le=p.publiee_le, abandonnee_le=p.abandonnee_le,
            auteur_libelle=_libelle_compte(comptes.get(p.auteur_id)),
            publiee_par_libelle=_libelle_compte(comptes.get(p.publiee_par)) if p.statut == "publiee" else None,
            version_modele=p.version_modele, commit=p.commit, empreinte_modele=p.empreinte_modele,
            empreinte_donnees=p.empreinte_donnees, travail_id=travaux.get(p.id),
        )
        for p in pubs
    ]


def _publication(bd: Session, publication_id: int) -> Publication:
    publication = bd.get(Publication, publication_id)
    if publication is None:
        raise HTTPException(404, "Publication inconnue")
    return publication


def _enregistrer(fichier: UploadFile) -> Path:
    """Copie le fichier déposé dans un dossier temporaire propre à la requête (jamais un chemin fourni
    par le client) ; 413 au-delà de ``TAILLE_MAX`` (le dossier est alors supprimé)."""
    dossier = Path(tempfile.mkdtemp(prefix="sahelpredict-depot-"))
    chemin = dossier / "fichier_pam.csv"
    taille = 0
    try:
        with open(chemin, "wb") as sortie:
            while morceau := fichier.file.read(MORCEAU):
                taille += len(morceau)
                if taille > TAILLE_MAX:
                    raise HTTPException(413, MSG_TROP_VOLUMINEUX)
                sortie.write(morceau)
    except BaseException:
        shutil.rmtree(dossier, ignore_errors=True)
        raise
    return chemin


@routeur.post("/publications/preparations", status_code=202, response_model=TravailSortie)
def lancer_preparation(
    fichier: Annotated[UploadFile | None, File(description=DESCRIPTION_FICHIER)] = None,
    acteur: Compte = Depends(administrateur), ip: str = Depends(adresse_ip), bd: Session = Depends(session),
) -> TravailSortie:
    pp = _taches()
    chemin = _enregistrer(fichier) if fichier is not None and fichier.filename else None
    try:
        try:
            # lancer journalise « preparation_lancee » dans la transaction qui crée le travail.
            travail = pp.lancer(bd, auteur_id=acteur.id, fichier=chemin, attendre=False, ip=ip)
        except pp.ErreurPreparation as e:
            raise HTTPException(409, str(e)) from None
    finally:
        if chemin is not None:  # lancer a copié le fichier dans le dossier du travail
            shutil.rmtree(chemin.parent, ignore_errors=True)
    return travail_sortie(bd, travail)


@routeur.get("/travaux/{travail_id}", response_model=TravailSortie)
def lire_travail(travail_id: int, bd: Session = Depends(session)) -> TravailSortie:
    travail = bd.get(Travail, travail_id)
    if travail is None:
        raise HTTPException(404, "Travail inconnu")
    sortie = travail_sortie(bd, travail)
    bd.rollback()  # relâche le verrou d'essai éventuellement pris par est_interrompu (lecture seule)
    return sortie


@routeur.get("/publications", response_model=list[PublicationAdmin])
def lister_publications(bd: Session = Depends(session)) -> list[PublicationAdmin]:
    pubs = bd.execute(select(Publication).order_by(Publication.cree_le.desc(), Publication.id.desc())).scalars().all()
    return publications_admin(bd, list(pubs))


@routeur.get("/publications/{publication_id}", response_model=PublicationDetail)
def detail_publication(publication_id: int, bd: Session = Depends(session)) -> PublicationDetail:
    publication = _publication(bd, publication_id)
    travail = publications.travail_de(bd, publication.id)
    donnees = publications.lire_donnees(travail) if publication.statut == "brouillon" else None
    refus = publications.motif_refus(bd, publication, travail, donnees, acquittement=None)
    rapport = publications.rapport_de(travail)
    detail = PublicationDetail(
        publication=publications_admin(bd, [publication])[0],
        travail=travail_sortie(bd, travail) if travail is not None else None,
        rapport=RapportQualite.model_validate(rapport) if rapport is not None else None,
        apercu_h3=affichage.grille_publication(bd, publication, 3),
        apercu_h4=affichage.grille_publication(bd, publication, 4),
        publiable=refus is None, motif_non_publiable=refus[1] if refus else None,
        acquittement_requis=publication.statut == "brouillon" and (rapport or {}).get("niveau") == "attention",
    )
    bd.rollback()  # lecture seule : relâche un éventuel verrou d'essai
    return detail


@routeur.post("/publications/{publication_id}/publier", response_model=PublicationAdmin)
def publier(
    publication_id: int, corps: PublierEntree, taches: BackgroundTasks,
    acteur: Compte = Depends(administrateur), ip: str = Depends(adresse_ip), bd: Session = Depends(session),
) -> PublicationAdmin:
    """Publie le brouillon ; les courriels des comptes abonnés partent après la réponse (tâche de
    fond, nouvelle session) : une panne d'envoi ne change ni la publication ni la réponse."""
    publication = publications.publier(bd, publication_id, acteur.id, corps.acquittement, ip)
    taches.add_task(notifications.envoyer_apres_publication)
    return publications_admin(bd, [publication])[0]


@routeur.post("/publications/{publication_id}/abandonner", response_model=PublicationAdmin)
def abandonner(
    publication_id: int, acteur: Compte = Depends(administrateur), ip: str = Depends(adresse_ip),
    bd: Session = Depends(session),
) -> PublicationAdmin:
    publication = publications.abandonner(bd, publication_id, acteur.id, ip)
    return publications_admin(bd, [publication])[0]
