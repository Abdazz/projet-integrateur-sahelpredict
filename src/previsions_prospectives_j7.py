"""Enregistre les prévisions du modèle livré (J7) pour les cibles de novembre 2026 à janvier 2027.

Origines août, septembre et octobre 2026 (h = 3) ; ces prix cibles n'étaient pas publiés le 03/12/2026.
Le fichier est commité avant leur publication : l'historique Git date la prévision.
Usage : python src/previsions_prospectives_j7.py
"""
import sys
from datetime import date
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
import predire as P  # noqa: E402

SORTIE = P.V.RACINE / "reports" / "previsions_prospectives" / "previsions_j7_h3_2026-11_a_2027-01.csv"

if __name__ == "__main__":
    T = pd.concat([P.tableau(h=3, mois_origine=o) for o in ("2026-08", "2026-09", "2026-10")], ignore_index=True)
    assert T["mois_cible"].min() == "2026-11" and T["mois_cible"].max() == "2027-01"
    T = T.drop(columns=["modele_seul"]).round(1)
    T["date_enregistrement"] = str(date.today())
    T["version_modele"] = P.fiche()["version"]
    T.to_csv(SORTIE, index=False)
    print(len(T), "prévisions ;", T.groupby("mois_cible").size().to_dict(), "; alertes :", int(T["alerte"].sum()))
