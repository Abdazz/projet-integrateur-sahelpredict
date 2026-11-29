"""Évaluation intermédiaire (jalon J5) : seuil et intervalle choisis sur la validation,
puis évaluation unique du modèle retenu sur le jeu de test (cibles d'octobre 2025 à septembre 2026).

Usage (depuis la racine du dépôt) : python src/evaluation.py
Prérequis : python src/entrainement.py (choix du modèle sur la validation croisée).
Sorties : reports/evaluation/ et une ligne « test » ajoutée au journal des expériences.
"""
import json
import sys
from datetime import datetime
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
import entrainement as E  # noqa: E402
import variables as V  # noqa: E402

DOSSIER = V.RACINE / "reports" / "evaluation"
SEUIL_EVT = 20            # hausse de plus de 20 % entre le dernier prix publié et la cible (J2)
SOUDURE = {6, 7, 8, 9}
N_BOOT = 2000


def evenement(d):
    """Hausse réelle de plus de 20 % (comparaison exacte, sans arrondi flottant)."""
    return d["prix_cible"] * 100 > (100 + SEUIL_EVT) * d["p0"]


def rappel_precision(alerte, evt):
    vp = int((alerte & evt).sum())
    return {"rappel": vp / evt.sum() if evt.sum() else np.nan,
            "precision": vp / alerte.sum() if alerte.sum() else np.nan,
            "alertes": int(alerte.sum()), "evenements": int(evt.sum()), "vrais_positifs": vp}


def regles_reference(d):
    return {"hausse_mois_precedent": d["p0"] > d["p_moins1"],
            "soudure": d["mois_cible"].str[5:].astype(int).isin(SOUDURE)}


def choisir_seuil(variation_prevue, evt, rappel_min=0.5):
    """Plus grand seuil (donc meilleure précision) garantissant un rappel >= rappel_min en validation."""
    meilleur = None
    for t in np.round(np.arange(-0.05, 0.301, 0.005), 3):
        rp = rappel_precision(variation_prevue > t, evt)
        if rp["rappel"] >= rappel_min and (meilleur is None or rp["precision"] > meilleur[1]["precision"]):
            meilleur = (float(t), rp)
    return meilleur


def bootstrap_mois(d, colonnes, graine=E.GRAINE):
    """MAE et gain par rééchantillonnage de mois entiers (tous marchés et céréales d'un mois ensemble)."""
    rng = np.random.default_rng(graine)
    mois = d["mois_cible"].unique()
    g = {c: d.assign(e=(d[c] - d["prix_cible"]).abs()).groupby("mois_cible")["e"].agg(["sum", "count"]).loc[mois]
         for c in colonnes}
    tirages = rng.integers(0, len(mois), size=(N_BOOT, len(mois)))
    out = {}
    for c in colonnes:
        s, n = g[c]["sum"].values, g[c]["count"].values
        out[c] = s[tirages].sum(axis=1) / n[tirages].sum(axis=1)
    return out


def ic(v):
    return [round(float(np.percentile(v, 2.5)), 2), round(float(np.percentile(v, 97.5)), 2)]


def metriques(d, c):
    e = d[c] - d["prix_cible"]
    return {"MAE": round(float(e.abs().mean()), 2), "MAPE_%": round(float(100 * (e.abs() / d["prix_cible"]).mean()), 2),
            "biais": round(float(e.mean()), 2), "n": int(len(d))}


def main():
    DOSSIER.mkdir(parents=True, exist_ok=True)
    df = V.charger()
    res = json.loads((V.RACINE / "reports" / "modelisation" / "resultats_validation.json").read_text(encoding="utf-8"))
    retenu = res["h3"]["retenu"]
    sortie = {"modele_retenu": retenu}

    # 1. Choix sur la validation (prévisions hors échantillon des 7 plis) : seuil d'alerte et intervalle
    val = pd.read_csv(V.RACINE / "reports" / "modelisation" / "predictions_validation_h3.csv", dtype={"mois_cible": str})
    evt_val = evenement(val)
    seuil_modele = choisir_seuil(val["prevision"] / val["p0"] - 1, evt_val)
    seuil_ref = choisir_seuil(val["naive_corrigee_saison"] / val["p0"] - 1, evt_val)
    regles_val = {k: rappel_precision(a, evt_val) for k, a in regles_reference(val).items()}
    err_log = np.log(val["prix_cible"] / val["prevision"])
    quantiles = err_log.groupby(val["cereale"]).quantile([0.10, 0.90]).unstack()
    couv_val = ((err_log >= quantiles.loc[val["cereale"], 0.10].values) &
                (err_log <= quantiles.loc[val["cereale"], 0.90].values)).mean()
    sortie["validation"] = {
        "seuil_alerte_modele": seuil_modele, "seuil_alerte_naive_corrigee": seuil_ref,
        "regles_reference": regles_val,
        "quantiles_erreur_log_intervalle_80": quantiles.round(4).to_dict(orient="index"),
        "couverture_validation": round(float(couv_val), 3)}

    # 2. Évaluation unique sur le test (h = 3 puis second modèle h = 4)
    date_test = datetime.now().strftime("%Y-%m-%d %H:%M")
    for h in (3, 4):
        X = V.construire(df, h)
        debut, fin = V.FENETRE_TEST
        limite = V.mois_plus(pd.Series([debut]), -h).iloc[0]
        app = X.index[X["mois_cible"] <= limite]
        test = X.index[(X["mois_cible"] >= debut) & (X["mois_cible"] <= fin)]
        p, _ = E.ajuster_predire(X, app, test, df, limite, retenu["modele"], retenu["residuel"], **retenu["reglages"])
        d = X.loc[test, ["mois_origine", "mois_cible", "market_id", "marche", "region", "cereale",
                         "p0", "p_moins1", "prix_cible"]].copy()
        d["prevision"] = p
        d = d.join(V.references(X.loc[test], df, limite))
        cols = ["prevision", "naive", "saisonniere", "naive_corrigee_saison"]
        bloc = {"lignes_apprentissage": int(len(app)), "fin_apprentissage": limite,
                "metriques": {c: metriques(d, c) for c in cols}}
        b = bootstrap_mois(d, cols)
        bloc["ic95_MAE"] = {c: ic(b[c]) for c in cols}
        for ref in ("naive", "naive_corrigee_saison"):
            gain = b[ref] - b["prevision"]
            bloc[f"gain_sur_{ref}"] = {"valeur": round(bloc["metriques"][ref]["MAE"] - bloc["metriques"]["prevision"]["MAE"], 2),
                                       "ic95": ic(gain), "part_tirages_positifs": round(float((gain > 0).mean()), 3)}
        if h == 3:
            # Intervalle de prédiction à 80 % : couverture et largeur sur le test
            q = quantiles.loc[d["cereale"]]
            d["borne_basse"] = d["prevision"] * np.exp(q[0.10].values)
            d["borne_haute"] = d["prevision"] * np.exp(q[0.90].values)
            dedans = (d["prix_cible"] >= d["borne_basse"]) & (d["prix_cible"] <= d["borne_haute"])
            bloc["intervalle_80"] = {
                "couverture": round(float(dedans.mean()), 3),
                "couverture_par_cereale": dedans.groupby(d["cereale"]).mean().round(3).to_dict(),
                "largeur_moyenne_FCFA": round(float((d["borne_haute"] - d["borne_basse"]).mean()), 1),
                "largeur_relative_%": round(float(100 * ((d["borne_haute"] - d["borne_basse"]) / d["prevision"]).mean()), 1)}
            # Alertes sur le test, seuil fixé en validation
            evt = evenement(d)
            bloc["alertes"] = {
                "modele": rappel_precision(d["prevision"] / d["p0"] - 1 > seuil_modele[0], evt),
                "naive_corrigee": rappel_precision(d["naive_corrigee_saison"] / d["p0"] - 1 > seuil_ref[0], evt),
                **{k: rappel_precision(a, evt) for k, a in regles_reference(d).items()}}
            # Cumul des fenêtres (validation croisée + test) pour le critère métier
            tout = pd.concat([val.assign(prevu=val["prevision"] / val["p0"] - 1),
                              d.assign(prevu=d["prevision"] / d["p0"] - 1)])
            evt_t = evenement(tout)
            bloc["alertes_cumul_2018_2026"] = {
                "modele": rappel_precision(tout["prevu"] > seuil_modele[0], evt_t),
                **{k: rappel_precision(a, evt_t) for k, a in regles_reference(tout).items()}}
            # Analyse des erreurs
            d["erreur"] = d["prevision"] - d["prix_cible"]
            d["erreur_abs"] = d["erreur"].abs()
            d["erreur_abs_ref"] = (d["naive_corrigee_saison"] - d["prix_cible"]).abs()
            bloc["par_cereale"] = d.groupby("cereale")[["erreur_abs", "erreur_abs_ref", "erreur"]].mean().round(1).to_dict(orient="index")
            bloc["par_region"] = d.groupby("region")[["erreur_abs", "erreur_abs_ref"]].mean().round(1).sort_values("erreur_abs").to_dict(orient="index")
            bloc["par_mois_cible"] = d.groupby("mois_cible")[["erreur_abs", "erreur_abs_ref", "erreur"]].mean().round(1).to_dict(orient="index")
            pm = d.groupby("marche")[["erreur_abs", "erreur_abs_ref"]].mean().round(1).sort_values("erreur_abs")
            bloc["marches_meilleurs"] = pm.head(5).to_dict(orient="index")
            bloc["marches_pires"] = pm.tail(5).to_dict(orient="index")
            pires = d.sort_values("erreur_abs", ascending=False).head(10)
            bloc["pires_cas"] = pires[["mois_origine", "mois_cible", "marche", "cereale", "p0", "prix_cible",
                                       "prevision", "naive_corrigee_saison"]].round(1).to_dict(orient="records")
            d.to_csv(DOSSIER / "predictions_test_h3.csv", index=False)
        sortie[f"test_h{h}"] = bloc
        print(f"h{h}", json.dumps(bloc["metriques"], ensure_ascii=False), flush=True)

    # 3. Critères de succès (J2)
    t3 = sortie["test_h3"]["metriques"]
    cv = res["h3"]["modeles"][retenu["modele"] + ("_residuel" if retenu["residuel"] else "")]
    cvref = res["h3"]["references"]
    sortie["critere_technique"] = {
        "MAE_modele": t3["prevision"]["MAE"], "seuil_0.85_naive": round(0.85 * t3["naive"]["MAE"], 2),
        "atteint_0.85": bool(t3["prevision"]["MAE"] <= 0.85 * t3["naive"]["MAE"]),
        "bat_naive_2018_2019": bool(cv["2018-2019"] < cvref["2018-2019"]["naive"]),
        "bat_naive_2021_2022": bool(cv["2021-2022"] < cvref["2021-2022"]["naive"]),
        "bat_naive_2025_2026": bool(t3["prevision"]["MAE"] < t3["naive"]["MAE"])}
    cum = sortie["test_h3"]["alertes_cumul_2018_2026"]
    meilleure_regle = max(cum[k]["precision"] for k in ("hausse_mois_precedent", "soudure"))
    sortie["critere_metier"] = {"rappel": round(cum["modele"]["rappel"], 3), "precision": round(cum["modele"]["precision"], 3),
                                "precision_cible": round(2 * meilleure_regle, 3),
                                "atteint": bool(cum["modele"]["rappel"] >= 0.5 and cum["modele"]["precision"] >= 2 * meilleure_regle)}
    sortie["date_utilisation_test"] = date_test

    (DOSSIER / "resultats_test.json").write_text(json.dumps(sortie, ensure_ascii=False, indent=1, default=float), encoding="utf-8")
    journal = pd.read_csv(E.JOURNAL)
    journal = journal[journal["modele"] != "TEST"]
    cle = retenu["modele"] + ("_residuel" if retenu["residuel"] else "")
    journal.loc[len(journal)] = {"date": date_test, "auteur": E.AUTEUR, "commit": E.commit(), "horizon": 3,
                                 "modele": "TEST", "variables": cle, "reglages_protocole":
                                 f"utilisation unique du jeu de test (cibles oct. 2025 à sept. 2026), réglages {retenu['reglages']}",
                                 "mae_moyenne": t3["prevision"]["MAE"], "mae_ecart_type": np.nan,
                                 "mae_validation_2024_2025": np.nan, "mae_par_pli": "",
                                 "commentaire": f"naïve {t3['naive']['MAE']} ; naïve corrigée {t3['naive_corrigee_saison']['MAE']}"}
    journal.to_csv(E.JOURNAL, index=False)
    print(json.dumps({k: sortie[k] for k in ("critere_technique", "critere_metier")}, ensure_ascii=False, default=float))


if __name__ == "__main__":
    main()
