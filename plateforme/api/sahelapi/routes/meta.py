"""Routes d'état de l'API et page Méthode."""
import json
from pathlib import Path

from fastapi import APIRouter, Depends
from sqlalchemy import text
from sqlalchemy.orm import Session

from ..config import reglages
from ..db import session
from ..modeles import Compte
from ..schemas import ConfigurationSortie
from ..securite import compte_courant
from .auth import MESSAGE_COURRIELS_DESACTIVES, MESSAGE_DEMANDE_FERMEE

routeur = APIRouter()

CONTENU_METHODE = Path(__file__).resolve().parent.parent / "contenu" / "methode.json"


def _fiche() -> dict:
    fiche = reglages().racine_depot / "modeles" / "fiche_modele.json"
    return json.loads(fiche.read_text(encoding="utf-8"))


@routeur.get("/sante")
def sante(bd: Session = Depends(session)) -> dict:
    bd.execute(text("SELECT 1"))
    return {"statut": "ok", "base": "ok", "version_modele": _fiche()["version"]}


@routeur.get("/configuration", response_model=ConfigurationSortie)
def configuration() -> ConfigurationSortie:
    """État public (sans session) : demande d'accès ouverte ou fermée, courriels en service ou non."""
    r = reglages()
    return ConfigurationSortie(
        demande_acces_ouverte=r.demande_acces_ouverte, courriels_actifs=r.courriels_actifs,
        message_demande_fermee=None if r.demande_acces_ouverte else MESSAGE_DEMANDE_FERMEE,
        message_courriels_desactives=None if r.courriels_actifs else MESSAGE_COURRIELS_DESACTIVES,
    )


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
