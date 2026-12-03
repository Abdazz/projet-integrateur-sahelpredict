"""Jalon J6 : seconde utilisation, déclarée, du jeu de test pour le seul candidat retenu en validation.

Le jeu de test (cibles d'octobre 2025 à septembre 2026) a servi une fois au J5 (29/11/2026 à 21 h 18).
Le candidat du J6 a été choisi sur la validation croisée seulement (src/amelioration.py). Il est évalué
ici une seule fois sur ce même test, pour le comparer au modèle du J5 sur les mêmes cas : ce test n'est
plus tout à fait neuf, ce que le rapport J6 indique. Le seuil d'alerte et l'intervalle à 80 % sont fixés
sur la validation avant la lecture du test. Le lot final (cibles publiées après septembre 2026) n'est
pas lu : il est réservé au rapport final.

Usage (depuis la racine du dépôt, après src/amelioration.py) : python src/evaluation_j6.py
Sorties : reports/amelioration/resultats_test_j6.json, predictions_test_j6_h3.csv, ligne TEST J6 du journal.
"""
import json
import sys
from datetime import datetime
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
import amelioration as A  # noqa: E402
import entrainement as E  # noqa: E402
import evaluation as E5  # noqa: E402
import variables as V  # noqa: E402
import variables_j6 as W  # noqa: E402

DOSSIER = A.DOSSIER


def wilson(k, n, z=1.96):
    """Intervalle de Wilson à 95 % d'une proportion k / n."""
    if n == 0:
        return [np.nan, np.nan]
    p = k / n
    centre = (p + z * z / (2 * n)) / (1 + z * z / n)
    demi = z * np.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / (1 + z * z / n)
    return [round(float(centre - demi), 3), round(float(centre + demi), 3)]


def alerte(a, evt):
    r = E5.rappel_precision(a, evt)
    r["ic95_rappel"] = wilson(r["vrais_positifs"], r["evenements"])
    r["ic95_precision"] = wilson(r["vrais_positifs"], r["alertes"])
    return {k: (round(v, 3) if isinstance(v, float) else v) for k, v in r.items()}


def prevoir(df, h, choix, debut, fin):
    """Apprentissage sur toutes les cibles <= debut - h, prévision des cibles de [debut ; fin]."""
    X = W.construire(df, h)
    limite = V.mois_plus(pd.Series([debut]), -h).iloc[0]
    app = X.index[X["mois_cible"] <= limite]
    test = X.index[(X["mois_cible"] >= debut) & (X["mois_cible"] <= fin)]
    p, _, _, _ = A.ajuster_predire(X, app, test, df, limite, choix["modele"], A.JEUX[choix["variables"]])
    d = X.loc[test, ["mois_origine", "mois_cible", "market_id", "marche", "region", "cereale",
                     "p0", "p_moins1", "prix_cible"]].copy()
    d = d.join(V.references(X.loc[test], df, limite))
    d["modele_seul"] = p
    d["prevision"] = (p + d["naive_corrigee_saison"]) / 2 if choix["combinaison"] else p
    return d, int(len(app)), limite


def main():
    df = V.charger()
    R = json.loads((DOSSIER / "resultats_j6.json").read_text(encoding="utf-8"))
    choix = R["choix"]
    assert choix["bat_la_reference"], "la règle de décision renvoie à la référence : rien à évaluer"

    # 1. Fixé sur la validation, avant la lecture du test : seuil d'alerte (même règle qu'au J5) et intervalle
    val = pd.read_csv(DOSSIER / "predictions_validation_j6_h3.csv", dtype={"mois_cible": str}).dropna(subset=["pli"])
    col = R["combinaisons" if choix["combinaison"] else "modeles"][choix["retenu"]]["colonne"]
    seuil, _ = E5.choisir_seuil(val[col] / val["p0"] - 1, E5.evenement(val))
    seuil_ref, _ = E5.choisir_seuil(val["naive_corrigee_saison"] / val["p0"] - 1, E5.evenement(val))
    q = pd.DataFrame(R["intervalle_80_validation"]).T.astype(float)
    sortie = {"retenu": choix["retenu"], "seuil_alerte_validation": seuil, "seuil_alerte_naive_corrigee": seuil_ref,
              "quantiles_intervalle_80": q.round(4).to_dict(orient="index"),
              "date_utilisation_test": datetime.now().strftime("%Y-%m-%d %H:%M"),
              "statut_test": "seconde utilisation, déclarée (première au J5 le 2026-11-29 à 21 h 18)"}

    # 2. Évaluation sur le test (h = 3 puis h = 4)
    j5 = pd.read_csv(V.RACINE / "reports" / "evaluation" / "predictions_test_h3.csv", dtype={"mois_cible": str})
    for h in (3, 4):
        d, n_app, limite = prevoir(df, h, choix, *V.FENETRE_TEST)
        cols = ["prevision", "modele_seul", "naive", "naive_corrigee_saison"]
        if h == 3:
            d = d.merge(j5[["mois_cible", "market_id", "cereale", "prevision"]].rename(columns={"prevision": "modele_j5"}),
                        on=["mois_cible", "market_id", "cereale"], how="left")
            assert d["modele_j5"].notna().all() and len(d) == len(j5)
            cols.append("modele_j5")
        b = E5.bootstrap_mois(d, cols)
        bloc = {"lignes_apprentissage": n_app, "fin_apprentissage": limite, "cas": int(len(d)),
                "metriques": {c: E5.metriques(d, c) for c in cols}, "ic95_MAE": {c: E5.ic(b[c]) for c in cols}}
        for ref in cols[1:]:
            g = b[ref] - b["prevision"]
            bloc[f"gain_sur_{ref}"] = {"valeur": round(bloc["metriques"][ref]["MAE"] - bloc["metriques"]["prevision"]["MAE"], 2),
                                       "ic95": E5.ic(g), "part_tirages_positifs": round(float((g > 0).mean()), 3)}
        if h == 3:
            qq = q.loc[d["cereale"]]
            d["borne_basse"] = d["prevision"] * np.exp(qq["0.1"].values)
            d["borne_haute"] = d["prevision"] * np.exp(qq["0.9"].values)
            dedans = (d["prix_cible"] >= d["borne_basse"]) & (d["prix_cible"] <= d["borne_haute"])
            bloc["intervalle_80"] = {"couverture": round(float(dedans.mean()), 3),
                                     "couverture_par_cereale": dedans.groupby(d["cereale"]).mean().round(3).to_dict(),
                                     "largeur_moyenne_FCFA": round(float((d["borne_haute"] - d["borne_basse"]).mean()), 1)}
            evt = E5.evenement(d)
            seuil_j5 = 0.065
            bloc["alertes"] = {
                "retenu_j6": alerte(d["prevision"] / d["p0"] - 1 > seuil, evt),
                "modele_j5": alerte(d["modele_j5"] / d["p0"] - 1 > seuil_j5, evt),
                "naive_corrigee": alerte(d["naive_corrigee_saison"] / d["p0"] - 1 > seuil_ref, evt),
                **{k: alerte(a, evt) for k, a in E5.regles_reference(d).items()}}
            d["erreur_abs"] = (d["prevision"] - d["prix_cible"]).abs()
            d["erreur_abs_ref"] = (d["naive_corrigee_saison"] - d["prix_cible"]).abs()
            bloc["par_mois_cible"] = d.groupby("mois_cible")[["erreur_abs", "erreur_abs_ref"]].mean().round(1).to_dict(orient="index")
            bloc["par_cereale"] = d.groupby("cereale")[["erreur_abs", "erreur_abs_ref"]].mean().round(1).to_dict(orient="index")
            d.to_csv(DOSSIER / "predictions_test_j6_h3.csv", index=False)
        sortie[f"test_h{h}"] = bloc
        print(f"h{h}", json.dumps(bloc["metriques"], ensure_ascii=False), flush=True)

    (DOSSIER / "resultats_test_j6.json").write_text(json.dumps(sortie, ensure_ascii=False, indent=1, default=float), encoding="utf-8")
    t3 = sortie["test_h3"]["metriques"]
    journal = pd.read_csv(E.JOURNAL)
    journal.loc[len(journal)] = {"date": sortie["date_utilisation_test"], "auteur": E.AUTEUR, "commit": E.commit(), "horizon": 3,
                                 "modele": "TEST J6", "variables": choix["retenu"],
                                 "reglages_protocole": "seconde utilisation, déclarée, du jeu de test (cibles oct. 2025 à sept. 2026)",
                                 "mae_moyenne": t3["prevision"]["MAE"], "mae_ecart_type": np.nan,
                                 "mae_validation_2024_2025": np.nan, "mae_par_pli": "",
                                 "commentaire": f"modèle J5 {t3['modele_j5']['MAE']} ; naïve corrigée {t3['naive_corrigee_saison']['MAE']} ; naïve {t3['naive']['MAE']}"}
    journal.to_csv(E.JOURNAL, index=False)
    print(json.dumps({k: v for k, v in sortie["test_h3"].items() if k.startswith(("gain", "alertes", "intervalle"))},
                     ensure_ascii=False, indent=1, default=float))


if __name__ == "__main__":
    main()
