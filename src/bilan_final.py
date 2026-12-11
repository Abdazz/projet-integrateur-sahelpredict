"""Rapport final : évaluation du modèle livré sur le lot final et audits « IA responsable » (séance 9).

1. Lot final : cibles postérieures à septembre 2026 (octobre 2026, mis en ligne par le PAM le 22/11/2026),
   jamais lues jusqu'ici. Le modèle livré v1.0 (modeles/, empreintes vérifiées) est évalué une seule fois,
   sans aucun réglage : c'est la seule évaluation entièrement hors échantillon du projet.
2. Audits sur le dernier pli de validation (cibles d'octobre 2024 à septembre 2025, embargo de 3 mois),
   sans relire le test, avec la configuration retenue au J6 réentraînée comme en validation :
   A1 erreur par région avec intervalle (sur les prédictions du test déjà publiées, lecture seule) ;
   A2 importance des variables par permutation (10 répétitions) ;
   A3 robustesse à une erreur de 10 % sur le dernier prix publié ;
   A4 coût : durée d'apprentissage, de prévision, taille et énergie (hypothèse : portable de 45 W).

Ce script n'écrit ni dans reports/journal_experiences.csv ni dans les résultats du J4 au J7.
Usage (depuis la racine du dépôt) : python src/bilan_final.py   (environ une minute)
Sorties : reports/bilan_final/bilan_final.json, lot_final_predictions.csv, figures reports/figures/rf_*.png
"""
import json
import sys
import time
from datetime import datetime
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parent))
import amelioration as A  # noqa: E402
import entrainement as E  # noqa: E402
import entrainer as T  # noqa: E402
import predire as P  # noqa: E402
import variables as V  # noqa: E402
import variables_j6 as W  # noqa: E402

SORTIE = V.RACINE / "reports" / "bilan_final"
FIG = V.RACINE / "reports" / "figures"
GRAINE, N_BOOT, N_PERM = 42, 2000, 10
PUISSANCE_W = 45
SEUIL_EVENEMENT = 0.20
PLI_AUDIT = {"2024-2025": ("2024-10", "2025-09")}
NOMS = {"r1": "variation sur 1 mois", "r3": "variation sur 3 mois", "r6": "variation sur 6 mois",
        "r12": "variation sur 12 mois", "ecart_region": "écart à la moyenne régionale",
        "ecart_national": "écart à la moyenne nationale", "var_region_3": "variation régionale sur 3 mois",
        "rel_mil": "prix relatif du mil", "rel_sorgho": "prix relatif du sorgho", "rel_mais": "prix relatif du maïs",
        "saison_an_passe": "même fenêtre l'an passé", "mois_sin": "mois cible (sinus)", "mois_cos": "mois cible (cosinus)",
        "ecart_voisins": "écart aux 3 marchés voisins", "var_voisins_3": "variation des voisins sur 3 mois",
        "ref_saison": "correction saisonnière", "cereale": "céréale", "region": "région"}


def r(x, n=2):
    return round(float(x), n)


def ic_bootstrap(erreurs, groupes, rng):
    """IC 95 % d'une MAE par bootstrap de groupes entiers (marchés ou mois)."""
    g = pd.Series(np.asarray(erreurs)).groupby(np.asarray(groupes)).agg(["sum", "count"])
    t = rng.integers(0, len(g), size=(N_BOOT, len(g)))
    v = g["sum"].values[t].sum(1) / g["count"].values[t].sum(1)
    return [r(np.percentile(v, 2.5)), r(np.percentile(v, 97.5))]


def gain_bootstrap(e_mod, e_ref, groupes, rng):
    d = pd.DataFrame({"m": np.asarray(e_mod), "r": np.asarray(e_ref), "g": np.asarray(groupes)}).groupby("g").agg(["sum", "count"])
    sm, sr, n = d[("m", "sum")].values, d[("r", "sum")].values, d[("m", "count")].values
    t = rng.integers(0, len(n), size=(N_BOOT, len(n)))
    g = (sr[t].sum(1) - sm[t].sum(1)) / n[t].sum(1)
    return {"gain": r((sr.sum() - sm.sum()) / n.sum()), "ic95": [r(np.percentile(g, 2.5)), r(np.percentile(g, 97.5))],
            "part_tirages_positifs": r((g > 0).mean(), 3)}


# ---------------------------------------------------------------- 1. Lot final
def lot_final(df):
    rng = np.random.default_rng(GRAINE)
    res, lignes = {"lecture": datetime.now().strftime("%d/%m/%Y %H:%M"),
                   "dernier_mois_publie": str(df["mois"].max())}, []
    for h in (3, 4):
        M = P.modele(h)                                   # empreinte SHA-256 vérifiée contre la fiche
        X = W.construire(df, h, pluie=False)
        L = X[X["mois_cible"] > T.FIN_APPRENTISSAGE].reset_index(drop=True)
        assert len(L) and L["mois_cible"].min() > M["fin_apprentissage"]
        p = P.appliquer(M, L)
        d = pd.concat([L[["mois_origine", "mois_cible", "market_id", "marche", "region", "cereale", "p0", "prix_cible"]], p], axis=1)
        d["h"] = h
        y = d["prix_cible"]
        e = {c: (d[c] - y).abs() for c in ("prevision", "modele_seul", "naive_corrigee", "naive")}
        evt = y / d["p0"] - 1 > SEUIL_EVENEMENT
        tp = int((evt & d["alerte"]).sum())
        res[f"h{h}"] = {
            "cas": int(len(d)), "mois_cible": sorted(d["mois_cible"].unique().tolist()),
            "mois_origine": sorted(d["mois_origine"].unique().tolist()),
            "mae": {c: r(e[c].mean()) for c in e},
            "ic95_mae_marches": {c: ic_bootstrap(e[c], d["market_id"], rng) for c in ("prevision", "naive_corrigee", "naive")},
            "gain_sur_naive_corrigee": gain_bootstrap(e["prevision"], e["naive_corrigee"], d["market_id"], rng),
            "gain_sur_naive": gain_bootstrap(e["prevision"], e["naive"], d["market_id"], rng),
            "biais": r((d["prevision"] - y).mean()),
            "variation_reelle_moyenne_pct": r(100 * (y / d["p0"] - 1).mean(), 1),
            "mape_pct": r(100 * (e["prevision"] / y).mean(), 1),
            "couverture_intervalle_80": r(((y >= d["borne_basse"]) & (y <= d["borne_haute"])).mean(), 3),
            "largeur_intervalle_80": r((d["borne_haute"] - d["borne_basse"]).mean(), 1),
            "par_cereale": {c: {"mae": r(g["prevision"].sub(g["prix_cible"]).abs().mean()),
                                "reference": r(g["naive_corrigee"].sub(g["prix_cible"]).abs().mean()), "cas": int(len(g))}
                            for c, g in d.groupby("cereale")},
            "alertes": {"hausses_reelles_plus_20pct": int(evt.sum()), "alertes_emises": int(d["alerte"].sum()),
                        "vrais_positifs": tp},
        }
        lignes.append(d)
    pd.concat(lignes).to_csv(SORTIE / "lot_final_predictions.csv", index=False)
    return res


# ---------------------------------------------------------------- 2. Audits sur le dernier pli de validation
def predire_comb(pipe, x):
    naive_c = x["p0"] * np.exp(x["ref_saison"])
    return (x["p0"] * np.exp(x["ref_saison"] + pipe.predict(x)) + naive_c) / 2


def audits(df):
    X = W.construire(df, 3, pluie=False)
    X = X[X["mois_cible"] < V.FENETRE_TEST[0]].copy()           # le test et le lot final ne sont pas lus
    (pli, app, val, limite), = list(E.plis(X, 3, PLI_AUDIT))
    Xs = V.ajouter_saison(X.loc[app.union(val)], df, limite)
    xa, xv = Xs.loc[app], Xs.loc[val].copy()
    durees = []
    for _ in range(5):
        t0 = time.perf_counter()
        pipe = A.pipeline("boosting", T.VARIABLES).fit(xa, xa["y"] - xa["ref_saison"])
        durees.append(time.perf_counter() - t0)
    y = xv["prix_cible"]
    base = predire_comb(pipe, xv)
    mae0 = float((base - y).abs().mean())
    out = {"pli": pli, "cas_apprentissage": int(len(xa)), "cas_evalues": int(len(xv)), "mae_reference_pli": r(mae0)}

    # A2 : importance par permutation (entrées du Gradient Boosting ; la moitié naïve corrigée reste inchangée)
    rng = np.random.default_rng(GRAINE)
    imp = {}
    naive_c = xv["p0"] * np.exp(xv["ref_saison"])
    for col in T.VARIABLES + ["ref_saison"] + V.CATEGORIELLES:
        hausses = []
        for _ in range(N_PERM):
            xp = xv.copy()
            xp[col] = rng.permutation(xp[col].values)
            prev = (xv["p0"] * np.exp(xv["ref_saison"] + pipe.predict(xp)) + naive_c) / 2
            hausses.append(float((prev - y).abs().mean()) - mae0)
        imp[col] = {"nom": NOMS[col], "hausse_mae": r(np.mean(hausses), 3), "ecart_type": r(np.std(hausses), 3)}
    out["importance_permutation"] = dict(sorted(imp.items(), key=lambda kv: -kv[1]["hausse_mae"]))

    # A3 : dernier prix publié faux de +/- 10 % (les variables qui en dépendent sont recalculées)
    rob = {}
    for f in (0.9, 1.1):
        x = xv.copy()
        lf = np.log(f)
        x["p0"] = x["p0"] * f
        for col in ("r1", "r3", "r6", "r12", "ecart_region", "ecart_national", "ecart_voisins"):
            x[col] = x[col] + lf                     # moyennes régionale et nationale supposées inchangées
        for c2 in V.CEREALES:
            autre = x["cereale"] != c2
            x.loc[autre, f"rel_{c2}"] = x.loc[autre, f"rel_{c2}"] - lf
        prev = predire_comb(pipe, x)
        rel = prev / base - 1
        rob[f"dernier_prix_x{f}"] = {"variation_moyenne_prevision_pct": r(100 * rel.mean(), 2),
                                     "variation_prevision_p10_p90_pct": [r(100 * rel.quantile(.1), 2), r(100 * rel.quantile(.9), 2)],
                                     "mae_avec_erreur": r((prev - y).abs().mean()), "mae_sans_erreur": r(mae0)}
    out["robustesse"] = rob

    # A4 : coût
    t0 = time.perf_counter()
    for _ in range(20):
        predire_comb(pipe, xv)
    t_pred = (time.perf_counter() - t0) / 20 / len(xv) * 1000
    d_app = float(np.median(durees))
    taille = {f"modele_h{h}.joblib": r((V.RACINE / "modeles" / f"modele_h{h}.joblib").stat().st_size / 1e6, 2) for h in (3, 4)}
    t0 = time.perf_counter()
    T.entrainer(df, 3)                                  # même apprentissage que le modèle livré, non sauvegardé
    d_complet = time.perf_counter() - t0
    out["cout"] = {"apprentissage_pli_s": r(d_app, 2), "apprentissage_complet_h3_s": r(d_complet, 2),
                   "prevision_ms_pour_1000": r(t_pred * 1000, 1), "taille_Mo": taille, "puissance_hypothese_W": PUISSANCE_W,
                   "energie_apprentissage_complet_mWh": r(1000 * PUISSANCE_W * d_complet / 3600, 1),
                   "energie_validation_7_plis_mWh": r(1000 * PUISSANCE_W * 7 * d_app / 3600, 1)}
    return out


def a1_regions():
    """Erreur par région sur le test (prédictions déjà publiées au J6, lecture seule), IC par bootstrap de cas."""
    d = pd.read_csv(V.RACINE / "reports" / "amelioration" / "predictions_test_j6_h3.csv", dtype={"mois_cible": str})
    rng = np.random.default_rng(GRAINE)
    out = {}
    for reg, g in d.groupby("region"):
        e = g["erreur_abs"].to_numpy()
        t = [rng.choice(e, len(e)).mean() for _ in range(N_BOOT)]
        out[reg] = {"cas": int(len(g)), "mae": r(e.mean(), 1), "ic95": [r(np.percentile(t, 2.5), 1), r(np.percentile(t, 97.5), 1)],
                    "reference": r(g["erreur_abs_ref"].mean(), 1), "biais": r((g["prevision"] - g["prix_cible"]).mean(), 1)}
    return dict(sorted(out.items(), key=lambda kv: -kv[1]["mae"]))


def figures(res):
    FIG.mkdir(parents=True, exist_ok=True)
    imp = res["audits"]["importance_permutation"]
    cles = [k for k in imp][:10][::-1]
    fig, ax = plt.subplots(figsize=(8, 4.2))
    ax.barh([imp[k]["nom"] for k in cles], [imp[k]["hausse_mae"] for k in cles],
            xerr=[imp[k]["ecart_type"] for k in cles], color="#2C6E9B")
    ax.set_xlabel("Hausse de la MAE à 3 mois quand la variable est permutée (FCFA/kg)")
    ax.spines[["top", "right"]].set_visible(False)
    fig.tight_layout()
    fig.savefig(FIG / "rf_importance_permutation.png", dpi=200)
    plt.close(fig)

    reg = res["a1_regions"]
    noms = list(reg)[::-1]
    fig, ax = plt.subplots(figsize=(8, 4.6))
    yv = np.arange(len(noms))
    m = [reg[k]["mae"] for k in noms]
    lo = [reg[k]["mae"] - reg[k]["ic95"][0] for k in noms]
    hi = [reg[k]["ic95"][1] - reg[k]["mae"] for k in noms]
    ax.errorbar(m, yv, xerr=[lo, hi], fmt="o", color="#2C6E9B", capsize=3, label="SahelPredict (IC à 95 %)")
    ax.scatter([reg[k]["reference"] for k in noms], yv, marker="D", color="#E0A458", label="Naïve corrigée de la saisonnalité", zorder=3)
    ax.set_yticks(yv, [k.replace("Boucle Du", "Boucle du") for k in noms])
    ax.set_xlabel("MAE à 3 mois sur le test 2025-2026 (FCFA/kg)")
    ax.legend(loc="lower right", fontsize=8, frameon=False)
    ax.spines[["top", "right"]].set_visible(False)
    fig.tight_layout()
    fig.savefig(FIG / "rf_mae_par_region.png", dpi=200)
    plt.close(fig)


def main():
    SORTIE.mkdir(parents=True, exist_ok=True)
    df = V.charger()
    res = {"lot_final": lot_final(df), "audits": audits(df), "a1_regions": a1_regions()}
    (SORTIE / "bilan_final.json").write_text(json.dumps(res, ensure_ascii=False, indent=2), encoding="utf-8")
    figures(res)
    lf = res["lot_final"]["h3"]
    print(f"Lot final h = 3 ({lf['cas']} cas, {lf['mois_cible']}) : MAE {lf['mae']['prevision']} contre "
          f"{lf['mae']['naive_corrigee']} (naïve corrigée) et {lf['mae']['naive']} (naïve)")
    print(f"Pli d'audit {res['audits']['pli']} : MAE {res['audits']['mae_reference_pli']}")


if __name__ == "__main__":
    main()
