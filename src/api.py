"""Jalon J7 : API web du prototype SahelPredict.

Lancer (depuis la racine du dépôt) : uvicorn src.api:app --port 8000   puis http://localhost:8000/docs
"""
import sys
from pathlib import Path
from typing import Literal, Optional

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field

sys.path.insert(0, str(Path(__file__).resolve().parent))
import predire as P  # noqa: E402

app = FastAPI(title="SahelPredict", version="1.0",
              description="Prévision à 3 ou 4 mois du prix de détail du mil, du sorgho et du maïs sur 40 marchés du "
                          "Burkina Faso (données PAM). Aide à la programmation ; réservé aux acteurs humanitaires.")


class Demande(BaseModel):
    marche: str = Field(..., min_length=1, max_length=60, examples=["Kaya"])
    cereale: Literal["mil", "sorgho", "mais", "maïs"] = Field(..., examples=["mil"])
    mois_reunion: Optional[str] = Field(None, pattern=r"^\d{4}-\d{2}$", examples=["2026-12"],
                                        description="Mois de la réunion de programmation (cible : mois suivant)")
    horizon: Optional[Literal[3, 4]] = Field(None, description="Utilisé seulement sans mois_reunion (3 par défaut)")


@app.get("/sante")
def sante():
    f = P.fiche()
    return {"etat": "ok", "version": f["version"], "entraine_le": f["date_entrainement"],
            "dernier_mois_publie": P.dernier_mois_publie(), "donnees_sha256": f["donnees"]["sha256"]}


@app.get("/marches")
def liste_marches():
    return P.marches().to_dict(orient="records")


@app.post("/predire")
def prevoir(d: Demande):
    try:
        r = P.predire(d.marche, d.cereale, mois_reunion=d.mois_reunion, h=d.horizon)
    except P.EntreeInvalide as e:
        raise HTTPException(status_code=422, detail=str(e))
    ev = P.fiche()["evaluation"]["test_oct2025_sept2026"]
    r["erreur_moyenne_test_fcfa"] = ev["mae_h3"] if r["horizon_mois"] == 3 else ev["mae_h4"]
    return r
