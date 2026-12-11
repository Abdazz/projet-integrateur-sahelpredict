"""Sélection du mois : les marchés et céréales que l'analyste retient pour la réunion (strictement personnelle)."""
from datetime import datetime
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Path, Response
from pydantic import BaseModel, StringConstraints, field_validator
from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from .. import affichage
from ..db import session
from ..confiance import NBSP
from ..exports.contexte import CONTROLES
from ..modeles import Compte, Marche, Selection
from ..schemas import Cereale, MoisReunion
from ..securite import compte_courant

routeur = APIRouter()


class NombreSelection(BaseModel):
    mois_reunion: str
    nombre: int


class SelectionSortie(BaseModel):
    market_id: int
    marche: str
    region: str
    cereale: str
    note: str
    ajoutee_le: datetime


class SelectionEntree(BaseModel):
    note: Annotated[str, StringConstraints(max_length=500)] = ""

    @field_validator("note")
    @classmethod
    def _sans_controle(cls, v: str) -> str:
        """Refuse les caractères de contrôle C0 (sauf \\n et \\t) : ils cassent HTML, PDF et Excel."""
        if CONTROLES.search(v):
            raise ValueError("la note contient des caractères de contrôle")
        return v


def _marche(bd: Session, market_id: int) -> Marche:
    marche = bd.get(Marche, market_id)
    if marche is None:
        raise HTTPException(404, "Marché inconnu ou non couvert")
    return marche


@routeur.get("/selections", response_model=list[NombreSelection])
def lister_selections(compte: Compte = Depends(compte_courant), bd: Session = Depends(session)) -> list[dict]:
    """Mois de réunion pour lesquels le compte a une sélection, du plus récent au plus ancien."""
    lignes = bd.execute(
        select(Selection.mois_reunion, func.count()).where(Selection.compte_id == compte.id)
        .group_by(Selection.mois_reunion).order_by(Selection.mois_reunion.desc())
    ).all()
    return [{"mois_reunion": m, "nombre": n} for m, n in lignes]


@routeur.get("/selections/{mois_reunion}", response_model=list[SelectionSortie])
def lire_selection(
    mois_reunion: Annotated[MoisReunion, Path()],
    compte: Compte = Depends(compte_courant), bd: Session = Depends(session),
) -> list[dict]:
    lignes = bd.execute(
        select(Selection, Marche).join(Marche, Marche.market_id == Selection.market_id)
        .where(Selection.compte_id == compte.id, Selection.mois_reunion == mois_reunion)
        .order_by(Marche.region, Marche.nom, Selection.cereale)
    ).all()
    return [_sortie(s, m) for s, m in lignes]


def _sortie(s: Selection, m: Marche) -> dict:
    return {"market_id": m.market_id, "marche": m.nom, "region": m.region, "cereale": s.cereale,
            "note": s.note, "ajoutee_le": s.ajoutee_le}


@routeur.put("/selections/{mois_reunion}/{market_id}/{cereale}", response_model=SelectionSortie)
def ajouter_ou_modifier(
    mois_reunion: Annotated[MoisReunion, Path()], market_id: Annotated[int, Path()],
    cereale: Annotated[Cereale, Path()], entree: SelectionEntree,
    compte: Compte = Depends(compte_courant), bd: Session = Depends(session),
) -> dict:
    """Crée la sélection ou met à jour sa note (idempotent, sans doublon grâce à la contrainte d'unicité).

    Seuls les mois de réunion ayant une publication peuvent recevoir une sélection (404 sinon).
    """
    marche = _marche(bd, market_id)
    if affichage.publication_de_reunion(bd, mois_reunion) is None:
        raise HTTPException(404, f"Aucune publication pour la réunion de {mois_reunion}{NBSP}: sélection impossible.")
    requete = insert(Selection).values(
        compte_id=compte.id, mois_reunion=mois_reunion, market_id=market_id, cereale=cereale, note=entree.note)
    bd.execute(requete.on_conflict_do_update(constraint="uq_selections_element", set_={"note": entree.note}))
    bd.commit()
    s = bd.execute(select(Selection).where(
        Selection.compte_id == compte.id, Selection.mois_reunion == mois_reunion,
        Selection.market_id == market_id, Selection.cereale == cereale)).scalar_one()
    return _sortie(s, marche)


@routeur.delete("/selections/{mois_reunion}/{market_id}/{cereale}", status_code=204)
def supprimer(
    mois_reunion: Annotated[MoisReunion, Path()], market_id: Annotated[int, Path()],
    cereale: Annotated[Cereale, Path()],
    compte: Compte = Depends(compte_courant), bd: Session = Depends(session),
) -> Response:
    _marche(bd, market_id)
    bd.execute(Selection.__table__.delete().where(
        Selection.compte_id == compte.id, Selection.mois_reunion == mois_reunion,
        Selection.market_id == market_id, Selection.cereale == cereale))
    bd.commit()
    return Response(status_code=204)
