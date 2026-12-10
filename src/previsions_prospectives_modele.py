"""Prévisions prospectives du modèle retenu au J5 et de la naïve corrigée de la saisonnalité
(retour de l'enseignant sur le J5, point 4.5), enregistrées avant la publication des prix visés.

Mêmes origines et cibles que les prévisions naïves du 24/11/2026 : origines août, septembre et
octobre 2026 (derniers mois publiés), cibles novembre 2026, décembre 2026 et janvier 2027 (h = 3).
Le modèle (Random Forest résiduel, réglages du J4) est ajusté sur toutes les cibles publiées
(jusqu'à octobre 2026) ; les indices saisonniers sont appris sur les mêmes mois.
Ce contrôle est une illustration (environ 120 cas pour novembre), pas une évaluation.

Usage : python src/previsions_prospectives_modele.py
Sortie : reports/previsions_prospectives/previsions_modele_h3_2026-11_a_2027-01.csv
"""
import json
import sys
from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
import entrainement as E  # noqa: E402
import variables as V  # noqa: E402

ORIGINES = ["2026-08", "2026-09", "2026-10"]
SORTIE = V.RACINE / "reports" / "previsions_prospectives" / "previsions_modele_h3_2026-11_a_2027-01.csv"


def main():
    df = V.charger()
    fin = df["mois"].max()
    res = json.loads((V.RACINE / "reports" / "modelisation" / "resultats_validation.json").read_text(encoding="utf-8"))
    r = res["h3"]["retenu"]
    X = V.construire(df, 3, sans_cible=True)
    app = X.index[X["prix_cible"].notna() & (X["mois_cible"] <= fin)]
    cib = X.index[X["mois_origine"].isin(ORIGINES)]
    assert X.loc[cib, "prix_cible"].isna().all(), "une cible est déjà publiée : ce ne serait plus une prévision"
    p, _ = E.ajuster_predire(X, app, cib, df, fin, r["modele"], r["residuel"], **r["reglages"])
    refs = V.references(X.loc[cib], df, fin)
    q = json.loads((V.RACINE / "reports" / "evaluation" / "resultats_test.json").read_text(encoding="utf-8"))
    quant = q["validation"]["quantiles_erreur_log_intervalle_80"]
    seuil = q["validation"]["seuil_alerte_modele"][0]
    d = X.loc[cib, ["marche", "region", "cereale", "mois_origine", "mois_cible", "p0"]].copy()
    d.insert(0, "date_enregistrement", date.today().isoformat())
    d.insert(1, "commit", E.commit())
    d["prevision_modele"] = p.round(1)
    d["borne_basse_80"] = (p * np.exp([quant[c]["0.1"] for c in d["cereale"]])).round(1)
    d["borne_haute_80"] = (p * np.exp([quant[c]["0.9"] for c in d["cereale"]])).round(1)
    d["alerte_modele"] = p / d["p0"] - 1 > seuil
    d["prevision_naive_corrigee"] = refs["naive_corrigee_saison"].round(1)
    d["prevision_naive"] = refs["naive"].round(1)
    d = d.rename(columns={"p0": "prix_origine"}).sort_values(["mois_cible", "region", "marche", "cereale"])
    SORTIE.parent.mkdir(parents=True, exist_ok=True)
    d.to_csv(SORTIE, index=False)
    print(len(d), "prévisions ;", d.groupby("mois_cible").size().to_dict(), "; alertes :", int(d["alerte_modele"].sum()))


if __name__ == "__main__":
    main()
