"""Jalon J7 : API web du prototype SahelPredict.

Lancer (depuis la racine du dépôt) :
    export SAHELPREDICT_CLE_API="une-cle-longue"   puis   uvicorn src.api:app --port 8000   (http://localhost:8000/docs)
Diffusion réservée aux acteurs humanitaires (décision du J2) : /marches et /predire exigent l'en-tête X-Cle-API ;
sans clé configurée sur le serveur, ils répondent 503 (aucun accès ouvert par défaut). /sante reste libre.
"""
import hmac
import os
import sys
from pathlib import Path
from typing import Literal, Optional

from fastapi import Depends, FastAPI, HTTPException, Security
from fastapi.security import APIKeyHeader
from pydantic import BaseModel, Field

sys.path.insert(0, str(Path(__file__).resolve().parent))
import predire as P  # noqa: E402

app = FastAPI(title="SahelPredict", version="1.0",
              description="Prévision à 3 ou 4 mois du prix de détail du mil, du sorgho et du maïs sur 40 marchés du "
                          "Burkina Faso (données PAM). Aide à la programmation ; réservé aux acteurs humanitaires.")


EN_TETE_CLE = APIKeyHeader(name="X-Cle-API", auto_error=False)


def verifier_cle(cle: Optional[str] = Security(EN_TETE_CLE)):
    """Compare la clé reçue à SAHELPREDICT_CLE_API en temps constant."""
    attendue = os.environ.get("SAHELPREDICT_CLE_API", "")
    if not attendue:
        raise HTTPException(status_code=503, detail="Clé d'API non configurée sur le serveur (SAHELPREDICT_CLE_API)")
    if not cle or not hmac.compare_digest(cle.encode(), attendue.encode()):
        raise HTTPException(status_code=401, detail="Clé d'API absente ou invalide (en-tête X-Cle-API)")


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


@app.get("/marches", dependencies=[Depends(verifier_cle)])
def liste_marches():
    return P.marches().to_dict(orient="records")


@app.post("/predire", dependencies=[Depends(verifier_cle)])
def prevoir(d: Demande):
    try:
        r = P.predire(d.marche, d.cereale, mois_reunion=d.mois_reunion, h=d.horizon)
    except P.EntreeInvalide as e:
        raise HTTPException(status_code=422, detail=str(e))
    ev = P.fiche()["evaluation"]["test_oct2025_sept2026"]
    r["erreur_moyenne_test_fcfa"] = ev["mae_h3"] if r["horizon_mois"] == 3 else ev["mae_h4"]
    return r
