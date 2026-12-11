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


def _sortie(cree_le, marche: Marche) -> dict:
    return {"market_id": marche.market_id, "marche": marche.nom, "region": marche.region,
            "region_libelle": libelles.libelle_region(marche.region), "cree_le": cree_le}


@routeur.get("/favoris", response_model=list[FavoriSortie])
def lister_favoris(compte: Compte = Depends(compte_courant), bd: Session = Depends(session)) -> list[dict]:
    lignes = bd.execute(
        select(Favori, Marche).join(Marche, Marche.market_id == Favori.market_id)
        .where(Favori.compte_id == compte.id).order_by(Marche.nom, Marche.market_id)
    ).all()
    return [_sortie(f.cree_le, m) for f, m in lignes]


@routeur.put("/favoris/{market_id}", response_model=FavoriSortie)
def suivre(
    market_id: Annotated[int, Path()],
    compte: Compte = Depends(compte_courant), bd: Session = Depends(session),
) -> dict:
    """Suit le marché (idempotent : un second appel ne crée rien et garde la date d'origine).

    Insertion ou lecture de la ligne existante dans la même transaction ; si un DELETE simultané retire
    la ligne entre les deux, l'insertion est rejouée (jamais d'erreur 500).
    """
    marche = _marche(bd, market_id)
    cree_le = None
    while cree_le is None:
        cree_le = bd.execute(
            insert(Favori).values(compte_id=compte.id, market_id=market_id)
            .on_conflict_do_nothing().returning(Favori.cree_le)
        ).scalar_one_or_none()
        if cree_le is None:  # déjà suivi : date d'origine conservée
            cree_le = bd.execute(select(Favori.cree_le).where(
                Favori.compte_id == compte.id, Favori.market_id == market_id)).scalar_one_or_none()
    bd.commit()
    return _sortie(cree_le, marche)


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
