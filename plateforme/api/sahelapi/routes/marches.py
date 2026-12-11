"""Marchés : liste, fiche (voisins, aperçu du mois suivant), séries de prix et prévisions passées."""
import math
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Path, Query
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from .. import affichage, confiance, libelles
from ..db import session
from ..modeles import CEREALES, Compte, Marche, Prevision, Prix, Publication
from ..schemas import (
    Cereale, FicheMarche, MarcheSortie, MoisReunion, PointSerie, PrevisionPassee, Qualite, Voisin,
)
from ..securite import compte_courant

routeur = APIRouter()

PREMIER_MOIS = "2015-01"
HORIZON_SUIVI = 3          # horizon mesuré par le bandeau de confiance
NOMBRE_VOISINS = 3
RAYON_TERRE_KM = 6371.0088


def _distance_km(a: Marche, b: Marche) -> float:
    """Distance de haversine entre deux marchés, en kilomètres."""
    p1, p2 = math.radians(a.latitude), math.radians(b.latitude)
    delta = math.radians(b.longitude - a.longitude)
    h = math.sin((p2 - p1) / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(delta / 2) ** 2
    return 2 * RAYON_TERRE_KM * math.asin(math.sqrt(h))


def _marche(bd: Session, market_id: int) -> Marche:
    marche = bd.get(Marche, market_id)
    if marche is None:
        raise HTTPException(404, "Marché inconnu ou non couvert")
    return marche


@routeur.get("/marches", response_model=list[MarcheSortie])
def lister_marches(
    _: Compte = Depends(compte_courant), bd: Session = Depends(session)
) -> list[Marche]:
    return list(bd.execute(select(Marche).order_by(Marche.region, Marche.nom)).scalars())


@routeur.get("/marches/{market_id}", response_model=FicheMarche)
def fiche_marche(
    market_id: Annotated[int, Path()],
    mois_reunion: Annotated[MoisReunion | None, Query()] = None,
    compte: Compte = Depends(compte_courant), bd: Session = Depends(session),
) -> FicheMarche:
    """Fiche du marché pour la réunion : mêmes lignes que la grille de réunion, filtrées par marché."""
    marche = _marche(bd, market_id)
    mois = mois_reunion or affichage.mois_reunion_courant()
    dernier = affichage.dernier_mois_publie(bd)
    grille, apercu = [], []
    if dernier is not None and affichage.horizon(mois, dernier) < 5:
        publication = affichage.publication_de_reunion(bd, mois)
        if publication is None:
            raise HTTPException(404, f"Aucune publication pour la réunion de {mois}")
        h = affichage.horizon_de_publication(publication, mois)
        etat = confiance.etat_reunion(bd, h, avant=publication.publiee_le)
        grille = affichage.lignes(bd, mois, compte.id, etat)
        apercu = affichage.lignes_apercu(bd, publication, mois)

    autres = [m for m in bd.execute(select(Marche)).scalars() if m.market_id != marche.market_id]
    proches = sorted(((round(_distance_km(marche, m), 1), m) for m in autres),
                     key=lambda t: (t[0], t[1].market_id))[:NOMBRE_VOISINS]
    qualites = affichage.qualites(bd, dernier) if dernier else {}
    vide = Qualite(figees_24m=0, manquants_24m=0, suspects_24m=0)
    return FicheMarche(
        **MarcheSortie.model_validate(marche, from_attributes=True).model_dump(),
        voisins=[Voisin(**MarcheSortie.model_validate(m, from_attributes=True).model_dump(),
                        distance_km=d, lignes=[l for l in grille if l.market_id == m.market_id])
                 for d, m in proches],
        lignes=[l for l in grille if l.market_id == marche.market_id],
        apercu_mois_suivant=[l for l in apercu if l.market_id == marche.market_id],
        qualite={c: qualites.get((marche.market_id, c), vide) for c in CEREALES},
        libelles_cereales={c: libelles.libelle_cereale(c) for c in CEREALES},
    )


@routeur.get("/marches/{market_id}/series", response_model=list[PointSerie])
def serie(
    market_id: Annotated[int, Path()], cereale: Annotated[Cereale, Query()],
    _: Compte = Depends(compte_courant), bd: Session = Depends(session),
) -> list[PointSerie]:
    """Un point par mois de 2015-01 au dernier mois chargé pour ce marché ; prix nul si manquant."""
    _marche(bd, market_id)
    dernier = bd.execute(select(func.max(Prix.mois)).where(Prix.market_id == market_id)).scalar()
    if dernier is None:
        return []
    lignes = {p.mois: p for p in bd.execute(
        select(Prix).where(Prix.market_id == market_id, Prix.cereale == cereale)).scalars()}
    debut, fin = affichage.indice_mois(PREMIER_MOIS), affichage.indice_mois(dernier)
    points = []
    for i in range(debut, fin + 1):
        mois = affichage.mois_depuis_indice(i)
        p = lignes.get(mois)
        points.append(PointSerie(mois=mois, prix=p.prix if p else None,
                                 fige=bool(p and p.fige), suspect=bool(p and p.suspect)))
    return points


@routeur.get("/marches/{market_id}/previsions-passees", response_model=list[PrevisionPassee])
def previsions_passees(
    market_id: Annotated[int, Path()], cereale: Annotated[Cereale, Query()],
    _: Compte = Depends(compte_courant), bd: Session = Depends(session),
) -> list[PrevisionPassee]:
    """Prévisions du modèle à h = 3 dont le prix réalisé existe, publiées avant l'arrivée des prix du mois.

    Même règle que le bandeau : l'arrivée est la première arrivée du mois entier
    (``confiance.arrivees_des_mois`` : plus ancien chargement de ses prix, révisions comprises) et seuls les mois suivis comptent (à partir de ``DEBUT_SUIVI``). Une seule prévision par
    mois cible : l'archivée d'abord, la plus anciennement publiée.
    """
    _marche(bd, market_id)
    arrivees = dict(confiance.arrivees_des_mois(bd))
    if not arrivees:
        return []
    lignes = bd.execute(
        select(Prevision.mois_cible, Publication.publiee_le, Publication.source, Prevision.prevision, Prix.prix)
        .join(Publication, Publication.id == Prevision.publication_id)
        .join(Prix, (Prix.market_id == Prevision.market_id) & (Prix.cereale == Prevision.cereale)
              & (Prix.mois == Prevision.mois_cible))
        .where(Prevision.market_id == market_id, Prevision.cereale == cereale,
               Prevision.horizon == HORIZON_SUIVI, Publication.methode == "modele", Publication.visible(),
               Prix.prix.is_not(None), Prevision.mois_cible.in_(arrivees))
        .order_by(Prevision.mois_cible, (Publication.source != "archive"), Publication.publiee_le,
                  Publication.id)
    ).all()
    retenues: dict[str, PrevisionPassee] = {}
    for m, le, _source, p, r in lignes:
        if m not in retenues and le < arrivees[m]:
            retenues[m] = PrevisionPassee(mois_cible=m, publiee_le=le, prevision=p, realise=r, erreur=p - r)
    return list(retenues.values())
