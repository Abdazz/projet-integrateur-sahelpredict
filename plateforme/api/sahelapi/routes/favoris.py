"""Marchés suivis : préférence personnelle d'un compte (les trois céréales), non journalisée."""
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Path, Response
from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from .. import libelles
from ..db import session
from ..modeles import Compte, Favori, Marche
from ..schemas import FavoriSortie
from ..securite import compte_courant

routeur = APIRouter()


def _marche(bd: Session, market_id: int) -> Marche:
    """Seuls les marchés retenus (table ``marches``) peuvent être suivis."""
    marche = bd.get(Marche, market_id)
    if marche is None:
        raise HTTPException(404, "Marché inconnu")
    return marche


def _sortie(favori: Favori, marche: Marche) -> dict:
    return {"market_id": marche.market_id, "marche": marche.nom, "region": marche.region,
            "region_libelle": libelles.libelle_region(marche.region), "cree_le": favori.cree_le}


@routeur.get("/favoris", response_model=list[FavoriSortie])
def lister_favoris(compte: Compte = Depends(compte_courant), bd: Session = Depends(session)) -> list[dict]:
    lignes = bd.execute(
        select(Favori, Marche).join(Marche, Marche.market_id == Favori.market_id)
        .where(Favori.compte_id == compte.id).order_by(Marche.nom, Marche.market_id)
    ).all()
    return [_sortie(f, m) for f, m in lignes]


@routeur.put("/favoris/{market_id}", response_model=FavoriSortie)
def suivre(
    market_id: Annotated[int, Path()],
    compte: Compte = Depends(compte_courant), bd: Session = Depends(session),
) -> dict:
    """Suit le marché (idempotent : un second appel ne crée rien et garde la date d'origine)."""
    marche = _marche(bd, market_id)
    bd.execute(insert(Favori).values(compte_id=compte.id, market_id=market_id).on_conflict_do_nothing())
    bd.commit()
    favori = bd.execute(select(Favori).where(
        Favori.compte_id == compte.id, Favori.market_id == market_id)).scalar_one()
    return _sortie(favori, marche)


@routeur.delete("/favoris/{market_id}", status_code=204)
def ne_plus_suivre(
    market_id: Annotated[int, Path()],
    compte: Compte = Depends(compte_courant), bd: Session = Depends(session),
) -> Response:
    _marche(bd, market_id)
    bd.execute(Favori.__table__.delete().where(
        Favori.compte_id == compte.id, Favori.market_id == market_id))
    bd.commit()
    return Response(status_code=204)
