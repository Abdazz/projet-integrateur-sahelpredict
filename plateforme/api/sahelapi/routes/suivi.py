"""Suivi des prévisions archivées (tous les utilisateurs connectés)."""
from dataclasses import asdict
from typing import Annotated

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from .. import suivi as service
from ..db import session
from ..modeles import Compte
from ..schemas import SuiviSortie
from ..securite import compte_courant

routeur = APIRouter()


@routeur.get("/suivi", response_model=SuiviSortie)
def suivi(
    horizon: Annotated[int, Query(ge=3, le=4)] = 3,
    _: Compte = Depends(compte_courant), bd: Session = Depends(session),
) -> dict:
    """Erreurs du modèle et de la référence, couverture de l'intervalle et alertes, par mois cible depuis novembre 2026."""
    return asdict(service.suivi(bd, horizon))
