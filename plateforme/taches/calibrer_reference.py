"""Calibration de la référence (naïve corrigée de la saisonnalité) à partir de la validation du J6.

Calcule, pour chaque horizon, le seuil d'alerte et les quantiles 10 % et 90 % de l'erreur logarithmique
de la référence, par céréale. Aucun script d'évaluation n'est lancé : seuls les fichiers de prévisions de
validation déjà produits sont lus.

Exécution : ``python -m taches.calibrer_reference`` (depuis plateforme/).
"""
import json
from datetime import date

import numpy as np
import pandas as pd

from sahelapi.config import reglages

CEREALES = ("mil", "sorgho", "mais")
FICHIERS = {
    "h3": "reports/amelioration/predictions_validation_j6_h3.csv",
    "h4": "reports/amelioration/predictions_validation_j6_h4.csv",
}
SORTIE = "plateforme/donnees/reference_calibration.json"


def _calibrer_horizon(chemin) -> dict:
    import evaluation  # fonctions pures de src/ (main protégé par __main__)

    d = pd.read_csv(chemin).dropna(subset=["naive_corrigee_saison", "prix_cible"])
    seuil = evaluation.choisir_seuil(
        d["naive_corrigee_saison"] / d["p0"] - 1, evaluation.evenement(d)
    )[0]
    erreur = np.log(d["prix_cible"] / d["naive_corrigee_saison"])
    quantiles = {
        c: [float(q) for q in erreur[d["cereale"] == c].quantile([0.1, 0.9])]
        for c in CEREALES
    }
    return {"seuil": float(seuil), "quantiles": quantiles}


def calibrer() -> dict:
    racine = reglages().racine_depot
    resultat = {h: _calibrer_horizon(racine / f) for h, f in FICHIERS.items()}
    resultat["source"] = list(FICHIERS.values())
    resultat["calcule_le"] = date.today().isoformat()
    return resultat


def lire() -> dict:
    """Lit le fichier versionné (utilisé par l'API)."""
    return json.loads((reglages().racine_depot / SORTIE).read_text(encoding="utf-8"))


def ecrire() -> dict:
    resultat = calibrer()
    chemin = reglages().racine_depot / SORTIE
    chemin.parent.mkdir(parents=True, exist_ok=True)
    chemin.write_text(json.dumps(resultat, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return resultat


if __name__ == "__main__":
    print(json.dumps(ecrire(), indent=2, ensure_ascii=False))
