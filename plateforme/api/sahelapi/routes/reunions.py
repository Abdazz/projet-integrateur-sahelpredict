"""Réunions du mois : liste, grille des prévisions affichées et synthèse régionale."""
from typing import Annotated

from fastapi import APIRouter, Depends, Path, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from .. import affichage
from ..db import session
from ..modeles import Compte, Prevision, Publication
from ..schemas import (
    Chiffres, EtatSortie, MoisReunion, Reunion, ReunionDisponible, SyntheseRegion, VariationMoyenne,
)
from ..securite import compte_courant

routeur = APIRouter()


@routeur.get("/reunions", response_model=list[ReunionDisponible])
def lister_reunions(
    _: Compte = Depends(compte_courant), bd: Session = Depends(session)
) -> list[ReunionDisponible]:
    """Mois de réunion ayant une publication du modèle, du plus récent au plus ancien."""
    cibles = bd.execute(
        select(Prevision.mois_cible).join(Publication, Publication.id == Prevision.publication_id)
        .where(Publication.methode == "modele", Publication.visible()).distinct()
    ).scalars().all()
    resultat = []
    for cible in sorted(cibles, reverse=True):
        reunion = affichage.mois_depuis_indice(affichage.indice_mois(cible) - 1)
        publication = affichage.publication_de_reunion(bd, reunion)
        resultat.append(ReunionDisponible(
            mois_reunion=reunion, mois_cible=cible, mois_origine=publication.mois_origine,
            horizon=affichage.horizon_de_publication(publication, reunion)))
    return resultat


@routeur.get("/reunions/{mois_reunion}", response_model=Reunion)
def reunion(
    mois_reunion: Annotated[MoisReunion, Path()],
    compte: Compte = Depends(compte_courant), bd: Session = Depends(session),
) -> Reunion:
    publication, h, etat, grille = affichage.grille_reunion(bd, mois_reunion, compte)
    dernier = affichage.dernier_mois_publie(bd)
    cible = affichage.mois_suivant(mois_reunion)
    if publication is None:
        h = affichage.horizon(mois_reunion, dernier) if dernier else 0
    return Reunion(
        mois_reunion=mois_reunion, mois_cible=cible,
        mois_origine=publication.mois_origine if publication else dernier,
        dernier_mois_publie=dernier, horizon=h, etat=EtatSortie.model_validate(etat),
        chiffres=Chiffres(**affichage.chiffres(grille)), lignes=grille)


@routeur.get("/regions/synthese", response_model=list[SyntheseRegion])
def synthese_regions(
    mois_reunion: Annotated[MoisReunion | None, Query()] = None,
    compte: Compte = Depends(compte_courant), bd: Session = Depends(session),
) -> list[dict]:
    """Alertes et variation moyenne par région et céréale (mois courant par défaut)."""
    mois = mois_reunion or affichage.mois_reunion_courant()
    return affichage.synthese(affichage.grille_reunion(bd, mois, compte)[3])
