"""Routes d'état de l'API et page Méthode."""
import json
from pathlib import Path

from fastapi import APIRouter, Depends
from sqlalchemy import text
from sqlalchemy.orm import Session

from ..config import reglages
from ..db import session
from ..modeles import Compte
from ..securite import compte_courant

routeur = APIRouter()

CONTENU_METHODE = Path(__file__).resolve().parent.parent / "contenu" / "methode.json"


def _fiche() -> dict:
    fiche = reglages().racine_depot / "modeles" / "fiche_modele.json"
    return json.loads(fiche.read_text(encoding="utf-8"))


@routeur.get("/sante")
def sante(bd: Session = Depends(session)) -> dict:
    bd.execute(text("SELECT 1"))
    return {"statut": "ok", "base": "ok", "version_modele": _fiche()["version"]}


@routeur.get("/methode")
def methode(_: Compte = Depends(compte_courant)) -> dict:
    """Page Méthode : texte rédigé (sections) enrichi des chiffres de la fiche du modèle."""
    fiche = _fiche()
    contenu = json.loads(CONTENU_METHODE.read_text(encoding="utf-8"))
    evaluation = fiche["evaluation"]
    return {
        "titre": contenu["titre"],
        "sections": contenu["sections"],
        "modele": {
            "nom": fiche["nom"], "version": fiche["version"],
            "date_entrainement": fiche["date_entrainement"], "description": fiche["modele"],
        },
        "performances": {
            "validation": evaluation["validation_croisee"],
            "test": evaluation["test_oct2025_sept2026"],
        },
        "alerte": fiche["alerte"],
        "intervalle_80": fiche["intervalle_80"],
        "limites": fiche["limites"],
        "donnees": {k: fiche["donnees"][k] for k in ("source", "periode", "marches", "regions")},
    }
