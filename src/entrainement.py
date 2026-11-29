"""Entraînement et validation croisée chronologique (jalon J4). Le jeu de test n'est pas utilisé.

Protocole :
  - cible : y = log(p(o+h) / p(o)), prévision du prix p(o) x exp(y prévu) ;
  - métrique principale : MAE en FCFA/kg sur le prix ;
  - validation croisée chronologique à fenêtre croissante : 7 plis annuels, cibles d'octobre
    à septembre, de 2018-2019 à 2024-2025 ; pour chaque pli, l'apprentissage ne garde que les
    lignes dont la cible est connue à la première origine du pli (mois de cible <= début - h) ;
  - jeu de test (cibles d'octobre 2025 à septembre 2026) réservé au J5 : contrôlé ici par assertion.

Usage (depuis la racine du dépôt) : python src/entrainement.py
Sorties : reports/journal_experiences.csv et reports/modelisation/.
"""
import itertools
import json
import subprocess
import sys
import time
from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import HistGradientBoostingRegressor, RandomForestRegressor
from sklearn.linear_model import Ridge
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

sys.path.insert(0, str(Path(__file__).resolve().parent))
import variables as V  # noqa: E402

GRAINE = 42
RACINE = V.RACINE
DOSSIER = RACINE / "reports" / "modelisation"
JOURNAL = RACINE / "reports" / "journal_experiences.csv"
AUTEUR = "A. A. ZOROM"


def pipeline(nom, residuel=False, **reglages):
    """Les pipelines comparés : préparation des colonnes et modèle enchaînés.
    residuel=True : le modèle apprend l'écart à la naïve corrigée de la saisonnalité."""
    num, cat = V.NUMERIQUES + (["ref_saison"] if residuel else []), V.CATEGORIELLES
    if nom == "ridge":
        prep = ColumnTransformer([("num", StandardScaler(), num),
                                  ("cat", OneHotEncoder(handle_unknown="ignore"), cat)])
        modele = Ridge(**{"alpha": 10.0, **reglages})
    else:
        prep = ColumnTransformer([("num", "passthrough", num),
                                  ("cat", OneHotEncoder(handle_unknown="ignore", sparse_output=False), cat)])
        if nom == "foret":
            modele = RandomForestRegressor(**{"n_estimators": 300, "min_samples_leaf": 20, "max_features": 0.5,
                                              "n_jobs": -1, "random_state": GRAINE, **reglages})
        elif nom == "boosting":
            modele = HistGradientBoostingRegressor(**{"learning_rate": 0.05, "max_iter": 300, "max_leaf_nodes": 15,
                                                      "min_samples_leaf": 40, "l2_regularization": 1.0,
                                                      "random_state": GRAINE, **reglages})
        else:
            raise ValueError(nom)
    return Pipeline([("prep", prep), ("modele", modele)])


def plis(X, h, fenetres=None):
    """Indices d'apprentissage et de validation de chaque pli annuel, avec embargo de h mois."""
    for nom, (debut, fin) in (fenetres or V.fenetres()).items():
        limite = V.mois_plus(pd.Series([debut]), -h).iloc[0]       # première origine du pli
        app = X.index[X["mois_cible"] <= limite]
        val = X.index[(X["mois_cible"] >= debut) & (X["mois_cible"] <= fin)]
        yield nom, app, val, limite


def mae(p, y):
    return float(np.mean(np.abs(p - y)))


def valider_references(X, df, h):
    res, pred = {}, []
    for nom, _, val, limite in plis(X, h):
        R = V.references(X.loc[val], df, limite)
        res[nom] = {k: mae(R[k], X.loc[val, "prix_cible"]) for k in R}
        pred.append(R.assign(pli=nom))
    return res, pd.concat(pred)


def ajuster_predire(X, app, val, df, limite, nom, residuel=False, **reglages):
    """Ajuste sur app, prévoit le prix sur val. En mode résiduel, la cible est
    y - ref_saison et la prévision repart de la naïve corrigée de la saisonnalité."""
    if residuel:
        X = V.ajouter_saison(X.loc[app.union(val)], df, limite)
        base_app, base_val = X.loc[app, "ref_saison"], X.loc[val, "ref_saison"]
    else:
        base_app = base_val = 0.0
    pipe = pipeline(nom, residuel, **reglages).fit(X.loc[app], X.loc[app, "y"] - base_app)
    return X.loc[val, "p0"] * np.exp(base_val + pipe.predict(X.loc[val])), pipe


def valider_modele(X, h, nom, df=None, residuel=False, **reglages):
    """MAE de chaque pli et prévisions hors échantillon (out-of-fold)."""
    res, pred = {}, []
    for pli, app, val, limite in plis(X, h):
        p, _ = ajuster_predire(X, app, val, df, limite, nom, residuel, **reglages)
        res[pli] = mae(p, X.loc[val, "prix_cible"])
        pred.append(pd.DataFrame({"pli": pli, "prevision": p}, index=val))
    return res, pd.concat(pred)


def commit():
    try:
        h = subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=RACINE, capture_output=True, text=True).stdout.strip()
        sale = subprocess.run(["git", "status", "--porcelain", "--untracked-files=no", "src"], cwd=RACINE, capture_output=True, text=True).stdout.strip()
        return h + ("+modifs" if sale else "")
    except OSError:
        return "inconnu"


def ligne(modele, variables, reglages, scores, commentaire, h):
    v = np.array(list(scores.values()))
    return {"date": date.today().isoformat(), "auteur": AUTEUR, "commit": commit(), "horizon": h,
            "modele": modele, "variables": variables, "reglages_protocole": reglages,
            "mae_moyenne": round(v.mean(), 2), "mae_ecart_type": round(v.std(ddof=1), 2),
            "mae_validation_2024_2025": round(scores["2024-2025"], 2),
            "mae_par_pli": json.dumps({k: round(x, 1) for k, x in scores.items()}),
            "commentaire": commentaire}


def main():
    t0 = time.time()
    DOSSIER.mkdir(parents=True, exist_ok=True)
    df = V.charger()
    journal, resultats = [], {}
    proto = "CV chronologique 7 plis annuels (cibles oct. à sept., 2018-2019 à 2024-2025), embargo h mois"
    vars_txt = "13 numériques + cereale, region (one-hot)"

    for h in (3, 4):
        X = V.construire(df, h)
        X = X[X["mois_cible"] < V.FENETRE_TEST[0]].copy()          # test réservé au J5
        assert X["mois_cible"].max() < V.FENETRE_TEST[0]
        refs, pred_refs = valider_references(X, df, h)
        resultats[f"h{h}"] = {"lignes": len(X), "references": refs, "modeles": {}}
        for k in ("naive", "saisonniere", "naive_corrigee_saison"):
            sc = {p: v[k] for p, v in refs.items()}
            journal.append(ligne(f"référence {k}", "prix connus", proto, sc, "sans apprentissage (indices saisonniers appris avant chaque pli)", h))

        colonnes = ["mois_origine", "mois_cible", "market_id", "marche", "region", "cereale",
                    "p0", "p_moins1", "prix_cible"]
        if h == 3:
            # Comparaison : 3 pipelines, chacun en version brute (cible y) et résiduelle
            # (cible y - ref_saison : écart à la meilleure référence)
            for residuel in (False, True):
                for nom in ("ridge", "foret", "boosting"):
                    cle = nom + ("_residuel" if residuel else "")
                    sc, _ = valider_modele(X, h, nom, df=df, residuel=residuel)
                    resultats["h3"]["modeles"][cle] = sc
                    journal.append(ligne(cle, vars_txt + (" + ref_saison" if residuel else ""),
                                         f"{proto} ; réglages par défaut", sc,
                                         "cible : écart à la naïve corrigée de la saisonnalité" if residuel
                                         else "cible : variation log du prix", h))
                    print(f"h3 {cle}: {np.mean(list(sc.values())):.2f}", flush=True)
            # Réglage du pipeline le plus prometteur (meilleure MAE moyenne en validation croisée)
            moy = {n: np.mean(list(s.values())) for n, s in resultats["h3"]["modeles"].items()}
            meilleur = min(moy, key=moy.get)
            nom, residuel = meilleur.replace("_residuel", ""), meilleur.endswith("_residuel")
            grilles = {
                "boosting": {"learning_rate": [0.03, 0.1], "max_leaf_nodes": [7, 15, 31], "min_samples_leaf": [20, 80]},
                "foret": {"min_samples_leaf": [10, 20, 50], "max_features": [0.3, 0.5, 1.0]},
                "ridge": {"alpha": [0.1, 1.0, 10.0, 100.0, 1000.0]},
            }
            grille = grilles[nom]
            essais = []
            for combo in itertools.product(*grille.values()):
                reg = dict(zip(grille, combo))
                sc, _ = valider_modele(X, h, nom, df=df, residuel=residuel, **reg)
                essais.append((np.mean(list(sc.values())), reg, sc))
                journal.append(ligne(meilleur, vars_txt, f"{proto} ; recherche sur grille {reg}", sc, "réglage", h))
            essais.sort(key=lambda e: e[0])
            _, reg_opt, sc_opt = essais[0]
            print(f"réglage {meilleur}: {reg_opt} -> {essais[0][0]:.2f}", flush=True)
            retenu = {"modele": nom, "residuel": residuel, "reglages": reg_opt, "mae_cv": sc_opt}
            resultats["h3"]["reglage"] = [{"mae": round(m, 2), "reglages": r} for m, r, _ in essais]
            resultats["h3"]["retenu"] = retenu
            _, pred = valider_modele(X, h, nom, df=df, residuel=residuel, **reg_opt)
        else:
            r = resultats["h3"]["retenu"]
            sc, pred = valider_modele(X, h, r["modele"], df=df, residuel=r["residuel"], **r["reglages"])
            cle = r["modele"] + ("_residuel" if r["residuel"] else "")
            resultats["h4"]["modeles"][cle] = sc
            journal.append(ligne(cle, vars_txt, f"{proto} ; réglages retenus à h = 3 {r['reglages']}",
                                 sc, "second modèle à 4 mois (retard de publication long)", h))
        sortie = X.loc[pred.index, colonnes].join(pred).join(pred_refs.drop(columns="pli"))
        sortie.to_csv(DOSSIER / f"predictions_validation_h{h}.csv", index=False)

    pd.DataFrame(journal).to_csv(JOURNAL, index=False)
    (DOSSIER / "resultats_validation.json").write_text(json.dumps(resultats, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"terminé en {time.time() - t0:.0f} s ; journal : {len(journal)} expériences")


if __name__ == "__main__":
    main()
