"""Compte de l'utilisateur connecté."""
from fastapi import APIRouter, Depends

from ..modeles import Compte
from ..schemas import CompteSortie
from ..securite import compte_courant

routeur = APIRouter()


@routeur.get("/moi", response_model=CompteSortie)
def moi(compte: Compte = Depends(compte_courant)) -> Compte:
    return compte
