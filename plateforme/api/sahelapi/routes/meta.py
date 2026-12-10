"""Routes d'état de l'API."""
import json

from fastapi import APIRouter, Depends
from sqlalchemy import text
from sqlalchemy.orm import Session

from ..config import reglages
from ..db import session

routeur = APIRouter()


@routeur.get("/sante")
def sante(bd: Session = Depends(session)) -> dict:
    bd.execute(text("SELECT 1"))
    fiche = reglages().racine_depot / "modeles" / "fiche_modele.json"
    version = json.loads(fiche.read_text(encoding="utf-8"))["version"]
    return {"statut": "ok", "base": "ok", "version_modele": version}
