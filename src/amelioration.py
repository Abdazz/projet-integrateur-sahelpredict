"""Jalon J6 : modèle amélioré et comparé.

Toutes les décisions sont prises sur la validation croisée du J4 (7 plis annuels, cibles d'octobre
à septembre, 2018-2019 à 2024-2025, embargo de h mois). Le jeu de test (cibles d'octobre 2025 à
septembre 2026), déjà utilisé une fois au J5, n'est pas lu ici. Le lot final (cibles publiées
après septembre 2026) est mis de côté pour le rapport final.

Règle de décision écrite le 03/12/2026, avant toute expérience du J6 (retours J4 et J5) :
  « Si le meilleur modèle ne bat pas la meilleure référence (naïve corrigée de la saisonnalité)
  en validation croisée, en moyenne ET sur au moins 4 plis sur 7, le prototype affiche la
  référence et le modèle n'est présenté qu'en comparaison. »

Expériences (h = 3) :
  - Random Forest résiduel du J5 (mêmes réglages) avec les variables du J4, + pluie, + voisins, + les deux ;
  - Gradient Boosting résiduel avec les mêmes jeux de variables ;
  - réseau de neurones (MLP 64 x 32, atelier de la séance 7) avec toutes les variables ;
  - combinaison à poids égaux de chaque modèle et de la naïve corrigée (poids fixés à l'avance) ;
  - classifieur des hausses de plus de 20 % comparé à l'alerte déduite de la prévision.
Pour chaque modèle : MAE par pli, gain sur la référence avec IC 95 % (bootstrap de mois entiers),
coûts (temps d'apprentissage, taille, temps de prédiction).

Usage (depuis la racine du dépôt) : python src/amelioration.py   (environ 10 minutes)
Sorties : reports/amelioration/ et lignes ajoutées au journal des expériences.
"""
import json
import pickle
import sys
import time
from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import HistGradientBoostingClassifier, HistGradientBoostingRegressor, RandomForestRegressor
from sklearn.metrics import average_precision_score
from sklearn.neural_network import MLPRegressor
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

sys.path.insert(0, str(Path(__file__).resolve().parent))
import entrainement as E  # noqa: E402
import variables as V  # noqa: E402
import variables_j6 as W  # noqa: E402

DOSSIER = V.RACINE / "reports" / "amelioration"
GRAINE = E.GRAINE
SEUIL_EVT = 0.20
N_BOOT = 2000

JEUX = {
    "J4": V.NUMERIQUES,
    "J4 + pluie": V.NUMERIQUES + W.NOUVELLES_PLUIE,
    "J4 + voisins": V.NUMERIQUES + W.NOUVELLES_VOISINS,
    "J4 + pluie + voisins": V.NUMERIQUES + W.NOUVELLES_PLUIE + W.NOUVELLES_VOISINS,
}


def pipeline(nom, numeriques, **reglages):
    """Pipelines résiduels : la cible est l'écart à la naïve corrigée de la saisonnalité (ref_saison en entrée)."""
    num, cat = numeriques + ["ref_saison"], V.CATEGORIELLES
    if nom == "mlp":
        prep = ColumnTransformer([("num", StandardScaler(), num), ("cat", OneHotEncoder(handle_unknown="ignore"), cat)])
        modele = MLPRegressor(hidden_layer_sizes=(64, 32), learning_rate_init=0.001, alpha=1e-3, max_iter=500,
                              early_stopping=True, validation_fraction=0.15, n_iter_no_change=20, random_state=GRAINE)
    else:
        prep = ColumnTransformer([("num", "passthrough", num),
                                  ("cat", OneHotEncoder(handle_unknown="ignore", sparse_output=False), cat)])
        if nom == "foret":
            modele = RandomForestRegressor(**{"n_estimators": 300, "min_samples_leaf": 50, "max_features": 0.5,
                                              "n_jobs": -1, "random_state": GRAINE, **reglages})
        elif nom == "boosting":
            modele = HistGradientBoostingRegressor(**{"learning_rate": 0.05, "max_iter": 300, "max_leaf_nodes": 15,
                                                      "min_samples_leaf": 40, "l2_regularization": 1.0,
                                                      "random_state": GRAINE, **reglages})
        else:
            raise ValueError(nom)
    return Pipeline([("prep", prep), ("modele", modele)])


def ajuster_predire(X, app, val, df, limite, nom, numeriques, **reglages):
    Xs = V.ajouter_saison(X.loc[app.union(val)], df, limite)
    t0 = time.time()
    pipe = pipeline(nom, numeriques, **reglages).fit(Xs.loc[app], Xs.loc[app, "y"] - Xs.loc[app, "ref_saison"])
    duree = time.time() - t0
    t1 = time.time()
    p = Xs.loc[val, "p0"] * np.exp(Xs.loc[val, "ref_saison"] + pipe.predict(Xs.loc[val]))
    return p, pipe, duree, (time.time() - t1) / len(val) * 1000


def valider(X, df, h, nom, numeriques, **reglages):
    scores, pred, couts = {}, [], {}
    for pli, app, val, limite in E.plis(X, h):
        p, pipe, duree, t_pred = ajuster_predire(X, app, val, df, limite, nom, numeriques, **reglages)
        scores[pli] = E.mae(p, X.loc[val, "prix_cible"])
        pred.append(pd.DataFrame({"pli": pli, "prevision": p}, index=val))
    couts = {"apprentissage_s": round(duree, 1), "taille_Mo": round(len(pickle.dumps(pipe)) / 1e6, 2),
             "prediction_ms_pour_1000": round(t_pred * 1000, 1)}
    return scores, pd.concat(pred), couts


def ic_gain(d, colonne, reference, graine=GRAINE):
    """Gain de MAE (référence - modèle) et IC 95 % par bootstrap de mois de cible entiers."""
    rng = np.random.default_rng(graine)
    e_m = (d[colonne] - d["prix_cible"]).abs().groupby(d["mois_cible"]).agg(["sum", "count"])
    s_r = (d[reference] - d["prix_cible"]).abs().groupby(d["mois_cible"]).sum().loc[e_m.index].values
    s_m, n = e_m["sum"].values, e_m["count"].values
    t = rng.integers(0, len(n), size=(N_BOOT, len(n)))
    g = (s_r[t].sum(1) - s_m[t].sum(1)) / n[t].sum(1)
    valeur = (s_r.sum() - s_m.sum()) / n.sum()
    return {"gain": round(float(valeur), 2), "ic95": [round(float(np.percentile(g, 2.5)), 2), round(float(np.percentile(g, 97.5)), 2)],
            "part_tirages_positifs": round(float((g > 0).mean()), 3), "mois": int(len(n))}


def seuil_rappel(score, evt, rappel_min=0.5):
    """Plus grand seuil gardant un rappel >= rappel_min (même règle qu'au J5)."""
    meilleur = None
    for t in np.unique(np.round(np.quantile(score, np.linspace(0, 1, 401)), 5)):
        a = score > t
        vp = int((a & evt).sum())
        if evt.sum() and vp / evt.sum() >= rappel_min and a.sum():
            pr = vp / a.sum()
            if meilleur is None or pr > meilleur["precision"]:
                meilleur = {"seuil": float(t), "rappel": round(vp / evt.sum(), 3), "precision": round(pr, 3), "alertes": int(a.sum())}
    return meilleur


def classifieur(X, df, h, numeriques):
    """Classifieur des hausses de plus de 20 % (probabilité hors échantillon, mêmes plis)."""
    pred = []
    for pli, app, val, limite in E.plis(X, h):
        Xs = V.ajouter_saison(X.loc[app.union(val)], df, limite)
        num = numeriques + ["ref_saison"]
        prep = ColumnTransformer([("num", "passthrough", num),
                                  ("cat", OneHotEncoder(handle_unknown="ignore", sparse_output=False), V.CATEGORIELLES)])
        clf = Pipeline([("prep", prep), ("modele", HistGradientBoostingClassifier(
            learning_rate=0.05, max_iter=300, max_leaf_nodes=15, min_samples_leaf=40, l2_regularization=1.0,
            class_weight="balanced", random_state=GRAINE))])
        evt = Xs.loc[app, "prix_cible"] > (1 + SEUIL_EVT) * Xs.loc[app, "p0"]
        clf.fit(Xs.loc[app], evt)
        pred.append(pd.DataFrame({"proba": clf.predict_proba(Xs.loc[val])[:, 1]}, index=val))
    return pd.concat(pred)


def ligne_journal(modele, variables, scores, commentaire, h=3):
    v = np.array(list(scores.values()))
    return {"date": date.today().isoformat(), "auteur": E.AUTEUR, "commit": E.commit(), "horizon": h,
            "modele": modele, "variables": variables,
            "reglages_protocole": "J6 : CV chronologique 7 plis annuels (2018-2019 à 2024-2025), embargo h mois",
            "mae_moyenne": round(v.mean(), 2), "mae_ecart_type": round(v.std(ddof=1), 2),
            "mae_validation_2024_2025": round(scores["2024-2025"], 2),
            "mae_par_pli": json.dumps({k: round(x, 1) for k, x in scores.items()}), "commentaire": commentaire}


def main():
    t0 = time.time()
    DOSSIER.mkdir(parents=True, exist_ok=True)
    df = V.charger()
    resultats, journal = {"regle_decision": __doc__.split("« ")[1].split(" »")[0]}, []
    h = 3
    X = W.construire(df, h)
    X = X[X["mois_cible"] < V.FENETRE_TEST[0]].copy()      # test et lot final non lus
    assert X["mois_cible"].max() < V.FENETRE_TEST[0]

    refs, pred_refs = E.valider_references(X, df, h)
    resultats["references"] = {k: {p: round(v[k], 2) for p, v in refs.items()} for k in ("naive", "naive_corrigee_saison")}
    base = X[["mois_cible", "market_id", "cereale", "p0", "prix_cible"]].join(pred_refs)

    experiences = [("foret", j) for j in JEUX] + [("boosting", j) for j in JEUX] + [("mlp", "J4 + pluie + voisins")]
    modeles, sorties = {}, base.copy()
    for nom, jeu in experiences:
        cle = f"{nom} | {jeu}"
        sc, pred, couts = valider(X, df, h, nom, JEUX[jeu])
        col = f"p_{len(modeles)}"
        sorties[col] = pred["prevision"]
        d = sorties.dropna(subset=[col])
        ref = resultats["references"]["naive_corrigee_saison"]
        modeles[cle] = {"colonne": col, "mae_par_pli": {k: round(v, 2) for k, v in sc.items()},
                        "mae_moyenne": round(float(np.mean(list(sc.values()))), 2),
                        "ecart_type": round(float(np.std(list(sc.values()), ddof=1)), 2),
                        "plis_gagnes_sur_reference": int(sum(sc[p] < ref[p] for p in sc)),
                        "gain_sur_naive_corrigee": ic_gain(d, col, "naive_corrigee_saison"),
                        "gain_sur_naive": ic_gain(d, col, "naive"),
                        "biais": round(float((d[col] - d["prix_cible"]).mean()), 2),
                        "couts": couts}
        journal.append(ligne_journal(f"{nom}_residuel", jeu, sc, f"J6 ; coûts {couts}"))
        print(f"{cle:38s} MAE {modeles[cle]['mae_moyenne']:6.2f}  plis gagnés {modeles[cle]['plis_gagnes_sur_reference']}/7  "
              f"gain {modeles[cle]['gain_sur_naive_corrigee']}", flush=True)
    resultats["modeles"] = modeles

    # Combinaisons à poids égaux (fixés à l'avance, sans réglage) : (modèle + naïve corrigée) / 2.
    # Motivation (J5) : le modèle et la référence se trompent sur des mois différents (gain de mars à mai,
    # perte d'octobre à décembre) ; la moyenne réduit la variance sans rien apprendre de plus.
    ref = resultats["references"]["naive_corrigee_saison"]
    combinaisons = {}
    for cle, m in list(modeles.items()):
        col = "c" + m["colonne"][1:]
        sorties[col] = (sorties[m["colonne"]] + sorties["naive_corrigee_saison"]) / 2
        d = sorties.dropna(subset=[col])
        sc = {p: E.mae(g[col], g["prix_cible"]) for p, g in d.groupby("pli")}
        combinaisons[f"combinaison | {cle}"] = {
            "colonne": col, "mae_par_pli": {k: round(v, 2) for k, v in sc.items()},
            "mae_moyenne": round(float(np.mean(list(sc.values()))), 2),
            "ecart_type": round(float(np.std(list(sc.values()), ddof=1)), 2),
            "plis_gagnes_sur_reference": int(sum(sc[p] < ref[p] for p in sc)),
            "gain_sur_naive_corrigee": ic_gain(d, col, "naive_corrigee_saison"),
            "gain_sur_naive": ic_gain(d, col, "naive"),
            "biais": round(float((d[col] - d["prix_cible"]).mean()), 2), "couts": m["couts"]}
        journal.append(ligne_journal(f"combinaison {cle.split(' | ')[0]}_residuel + naïve corrigée", cle.split(" | ")[1], sc,
                                     "J6 ; moyenne à poids égaux du modèle et de la naïve corrigée"))
        print(f"combinaison | {cle:28s} MAE {combinaisons['combinaison | ' + cle]['mae_moyenne']:6.2f}  plis gagnés "
              f"{combinaisons['combinaison | ' + cle]['plis_gagnes_sur_reference']}/7", flush=True)
    resultats["combinaisons"] = combinaisons

    # Choix et règle de décision (validation seulement) parmi tous les candidats
    candidats = {**modeles, **combinaisons}
    ref_moy = float(np.mean(list(ref.values())))
    meilleur = min(candidats, key=lambda k: candidats[k]["mae_moyenne"])
    m = candidats[meilleur]
    bat = m["mae_moyenne"] < ref_moy and m["plis_gagnes_sur_reference"] >= 4
    nom_m, jeu_meilleur = meilleur.replace("combinaison | ", "").split(" | ")
    resultats["choix"] = {"retenu": meilleur, "modele": nom_m, "variables": jeu_meilleur,
                          "combinaison": meilleur.startswith("combinaison"), "mae_moyenne": m["mae_moyenne"],
                          "reference_mae_moyenne": round(ref_moy, 2), "plis_gagnes": m["plis_gagnes_sur_reference"],
                          "gain_sur_naive_corrigee": m["gain_sur_naive_corrigee"], "bat_la_reference": bool(bat),
                          "prototype_affiche": meilleur if bat else "naive_corrigee_saison",
                          "candidats_compares": len(candidats)}

    # Alertes : alerte déduite de la prévision retenue contre classifieur dédié et références
    d = sorties.dropna(subset=[m["colonne"]]).copy()
    evt = (d["prix_cible"] > (1 + SEUIL_EVT) * d["p0"]).values
    score_deduit = (d[m["colonne"]] / d["p0"] - 1).values
    proba = classifieur(X, df, h, JEUX[jeu_meilleur]).loc[d.index, "proba"].values
    score_ref = (d["naive_corrigee_saison"] / d["p0"] - 1).values
    resultats["alertes_validation"] = {
        "evenements": int(evt.sum()), "cas": int(len(evt)), "frequence": round(float(evt.mean()), 3),
        "precision_moyenne_alerte_deduite": round(float(average_precision_score(evt, score_deduit)), 3),
        "precision_moyenne_classifieur": round(float(average_precision_score(evt, proba)), 3),
        "precision_moyenne_naive_corrigee": round(float(average_precision_score(evt, score_ref)), 3),
        "alerte_deduite_rappel_50": seuil_rappel(score_deduit, evt),
        "classifieur_rappel_50": seuil_rappel(proba, evt),
        "naive_corrigee_rappel_50": seuil_rappel(score_ref, evt)}
    sorties.loc[d.index, "proba_hausse"] = proba
    sorties.to_csv(DOSSIER / "predictions_validation_j6_h3.csv", index=False)

    # Intervalle à 80 % de la prévision retenue : quantiles des erreurs log de validation, par céréale
    err = np.log(d["prix_cible"] / d[m["colonne"]])
    q = err.groupby(d["cereale"]).quantile([0.10, 0.90]).unstack()
    resultats["intervalle_80_validation"] = {c: {"0.1": round(float(q.loc[c, 0.10]), 4), "0.9": round(float(q.loc[c, 0.90]), 4)} for c in q.index}

    # Second modèle à h = 4 avec le même candidat (mêmes réglages)
    X4 = W.construire(df, 4)
    X4 = X4[X4["mois_cible"] < V.FENETRE_TEST[0]].copy()
    refs4, pred_refs4 = E.valider_references(X4, df, 4)
    sc4, pred4, _ = valider(X4, df, 4, nom_m, JEUX[jeu_meilleur])
    d4 = X4.loc[pred4.index, ["mois_cible", "prix_cible", "p0", "cereale"]].join(pred4).join(pred_refs4.drop(columns="pli"))
    if resultats["choix"]["combinaison"]:
        d4["prevision"] = (d4["prevision"] + d4["naive_corrigee_saison"]) / 2
        sc4 = {p: E.mae(g["prevision"], g["prix_cible"]) for p, g in d4.groupby("pli")}
    r4 = {p: refs4[p]["naive_corrigee_saison"] for p in refs4}
    err4 = np.log(d4["prix_cible"] / d4["prevision"])
    q4 = err4.groupby(d4["cereale"]).quantile([0.10, 0.90]).unstack()
    resultats["h4"] = {"retenu": meilleur, "mae_moyenne": round(float(np.mean(list(sc4.values()))), 2),
                       "reference_mae_moyenne": round(float(np.mean(list(r4.values()))), 2),
                       "plis_gagnes": int(sum(sc4[p] < r4[p] for p in sc4)), "mae_par_pli": {k: round(v, 2) for k, v in sc4.items()},
                       "intervalle_80_validation": {c: {"0.1": round(float(q4.loc[c, 0.10]), 4), "0.9": round(float(q4.loc[c, 0.90]), 4)} for c in q4.index}}
    d4.to_csv(DOSSIER / "predictions_validation_j6_h4.csv", index=False)
    journal.append(ligne_journal(meilleur, jeu_meilleur, sc4, "J6 ; second modèle à 4 mois", h=4))

    resultats["duree_totale_s"] = round(time.time() - t0)
    (DOSSIER / "resultats_j6.json").write_text(json.dumps(resultats, ensure_ascii=False, indent=1, default=float), encoding="utf-8")
    pd.concat([pd.read_csv(E.JOURNAL), pd.DataFrame(journal)]).to_csv(E.JOURNAL, index=False)
    print(json.dumps({k: resultats[k] for k in ("choix", "alertes_validation", "h4")}, ensure_ascii=False, indent=1, default=float))


if __name__ == "__main__":
    main()
