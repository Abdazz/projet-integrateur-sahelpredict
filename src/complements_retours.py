"""Compléments demandés dans les retours de l'enseignant sur les jalons J2 à J5 (03/12/2026).

Ce script ne réentraîne aucun modèle et ne rejoue pas le test : il relit les données préparées
et les prévisions déjà enregistrées (validation croisée du J4, test du J5).

  1. Valeurs figées (retours J2 4.3 et J3 4.2) : nombre de suites de prix identiques par longueur
     sur les 43 marchés du critère de complétude, suites de 3 exactement par marché, part des
     valeurs neutralisées par marché sur toute la période ;
  2. Corrélation marché / région (retour J3 4.1) : sur les niveaux et sur les variations
     mensuelles, avec une moyenne régionale qui exclut le marché lui-même ;
  3. Critère métier sur le test seul (retour J5 4.1), avec intervalles de Wilson ;
  4. Biais par pli de validation (retour J5 4.4) ;
  5. Écarts entre réglages comparés à la dispersion entre plis (retour J4 4.2).

Usage (depuis la racine du dépôt) : python src/complements_retours.py
Sorties : reports/complements_retours.json et reports/valeurs_figees_par_marche.csv
"""
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
import nettoyage as N  # noqa: E402

RACINE = N.RACINE
RAPPORTS = RACINE / "reports"
SEUIL_EVT = 20
SOUDURE = {6, 7, 8, 9}


def grille43():
    """Prix bruts des 43 marchés du critère de complétude (avant neutralisation et exclusion)."""
    df = N.harmoniser(N.typer(N.perimetre(N.lire_brut())))
    g = N.grille(df, df["mois"].max())
    sel43 = N.selection_completude(g)
    infos = df.groupby("market_id")[["marche", "region"]].first()
    g = g[g["market_id"].isin(sel43)].sort_values(["market_id", "cereale", "mois"]).reset_index(drop=True)
    return g.join(infos, on="market_id")


def suites(s):
    """Longueurs des suites de valeurs identiques consécutives (hors trous)."""
    change = (s != s.shift()) | s.isna() | s.shift().isna()
    bloc = change.cumsum()
    t = s.groupby(bloc).agg(["size", "first"])
    t = t[t["first"].notna()]
    return t["size"].tolist()


def valeurs_figees(g, retenus):
    res = {}
    longueurs, par_marche = [], []
    for (mk, c), s in g.groupby(["market_id", "cereale"])["prix_brut"]:
        L = suites(s.reset_index(drop=True))
        longueurs += L
        par_marche.append({"market_id": mk, "cereale": c, "suites_3": sum(1 for x in L if x == 3),
                           "suites_4_plus": sum(1 for x in L if x >= 4)})
    vc = pd.Series(longueurs).value_counts().sort_index()
    res["periode"] = f"{g['mois'].min()} à {g['mois'].max()}"
    res["suites_par_longueur"] = {str(k): int(v) for k, v in vc.items() if k >= 2}
    pm = pd.DataFrame(par_marche).groupby("market_id")[["suites_3", "suites_4_plus"]].sum()
    infos = g.groupby("market_id")[["marche", "region"]].first()
    pm = pm.join(infos)
    res["suites_3_total"] = int(pm["suites_3"].sum())
    res["marches_avec_suite_3"] = int((pm["suites_3"] > 0).sum())
    res["suites_3_max_par_marche"] = (pm.sort_values("suites_3", ascending=False).head(8)
                                      .set_index("marche")["suites_3"].astype(int).to_dict())
    res["valeurs_supplementaires_si_seuil_3"] = int(2 * res["suites_3_total"])

    # Part des valeurs neutralisées (règle à 4 mois) sur toute la période, par marché
    g = g.copy()
    g["fige"] = g.groupby(["market_id", "cereale"])["prix_brut"].transform(N.marquer_figees).astype(bool)
    obs = g[g["prix_brut"].notna()]
    part = obs.groupby("market_id").agg(observes=("fige", "size"), figees=("fige", "sum"))
    part["part_figee_%"] = (100 * part["figees"] / part["observes"]).round(1)
    derniers = sorted(g.loc[g["mois"] <= N.FIN_SELECTION, "mois"].unique())[-24:]
    rec = obs[obs["mois"].isin(derniers)].groupby("market_id")["fige"].mean()
    part["part_figee_24_mois_%"] = (100 * rec).round(1)
    part = part.join(infos).join(pm[["suites_3", "suites_4_plus"]])
    part["retenu"] = part.index.isin(retenus)
    annees = g[g["fige"]].groupby("market_id")["mois"].apply(lambda m: ", ".join(sorted(m.str[:4].unique())))
    part["annees_figees"] = annees.reindex(part.index).fillna("")
    part = part.sort_values("part_figee_%", ascending=False)
    part.reset_index().to_csv(RAPPORTS / "valeurs_figees_par_marche.csv", index=False)
    r = part[part["retenu"]]
    res["retenus_part_figee_globale_%"] = round(float(100 * r["figees"].sum() / r["observes"].sum()), 2)
    res["retenus_mediane_part_figee_%"] = float(r["part_figee_%"].median())
    res["retenus_plus_de_5_%"] = r[r["part_figee_%"] > 5].set_index("marche")["part_figee_%"].to_dict()
    res["retenus_plus_de_10_%"] = r[r["part_figee_%"] > 10].set_index("marche")["part_figee_%"].to_dict()
    res["retenus_top"] = r.head(6).set_index("marche")[["part_figee_%", "part_figee_24_mois_%", "annees_figees"]].to_dict(orient="index")
    res["exclus"] = part[~part["retenu"]].set_index("marche")[["part_figee_%", "part_figee_24_mois_%"]].to_dict(orient="index")
    return res, g


def ndorola(g):
    """Séries de N'Dorola autour du cas suspect de décembre 2025, et suites figées du mil."""
    s = g[g["marche"] == "N'Dorola"]
    out = {}
    for c in ("mil", "sorgho", "mais"):
        x = s[s["cereale"] == c].set_index("mois")["prix_brut"]
        out[c] = {m: (None if pd.isna(v) else float(v)) for m, v in x.loc["2025-08":"2026-04"].items()}
    f = s[s["fige"]]
    out["mois_neutralises"] = f.groupby("cereale")["mois"].apply(lambda m: f"{m.min()} à {m.max()} ({m.size})").to_dict()
    return out


def correlation_region():
    """Corrélation entre un marché et la moyenne des AUTRES marchés de sa région (même céréale, même mois),
    sur les niveaux et sur les variations mensuelles (log)."""
    g = pd.read_csv(RACINE / "data" / "processed" / "prix_cereales_mensuels.csv", dtype={"mois": str})
    g = g.sort_values(["market_id", "cereale", "mois"]).reset_index(drop=True)
    g["dlog"] = g.groupby(["market_id", "cereale"])["prix"].transform(lambda s: np.log(s).diff())
    res = {}
    for col, nom in (("prix", "niveaux"), ("dlog", "variations_mensuelles")):
        grp = g.groupby(["region", "cereale", "mois"])[col]
        somme, n = grp.transform("sum"), grp.transform("count")
        present = g[col].notna().astype(int)
        autres = (somme - g[col].fillna(0)) / (n - present).replace(0, np.nan)
        incl = grp.transform("mean")
        ok = g[col].notna() & autres.notna()
        res[nom] = {
            "moyenne_regionale_incluant_le_marche": round(float(np.corrcoef(g.loc[ok, col], incl[ok])[0, 1]), 3),
            "moyenne_des_autres_marches": round(float(np.corrcoef(g.loc[ok, col], autres[ok])[0, 1]), 3),
            "n": int(ok.sum())}
        if nom == "variations_mensuelles":
            res[nom]["par_cereale_autres_marches"] = {
                c: round(float(np.corrcoef(g.loc[ok & (g["cereale"] == c), col], autres[ok & (g["cereale"] == c)])[0, 1]), 3)
                for c in ("mil", "sorgho", "mais")}
    # Pouvoir prédictif : variation passée (3 mois) des autres marchés de la région contre variation future (3 mois)
    w = np.log(g.pivot_table(index="mois", columns=["market_id", "cereale"], values="prix"))
    reg = g.groupby("market_id")["region"].first()
    futur, passe_reg, passe_propre = [], [], []
    for (mk, c) in w.columns:
        autres = [k for k in w.columns if k[1] == c and k[0] != mk and reg[k[0]] == reg[mk]]
        if not autres:
            continue
        r_autres = w[autres].mean(axis=1)
        futur.append(w[(mk, c)].shift(-3) - w[(mk, c)])
        passe_reg.append(r_autres - r_autres.shift(3))
        passe_propre.append(w[(mk, c)] - w[(mk, c)].shift(3))
    f, p, q = pd.concat(futur), pd.concat(passe_reg), pd.concat(passe_propre)
    ok = f.notna() & p.notna() & q.notna()
    res["correlation_variation_future_3_mois"] = {
        "avec_variation_regionale_passee_3_mois": round(float(np.corrcoef(f[ok], p[ok])[0, 1]), 3),
        "avec_variation_propre_passee_3_mois": round(float(np.corrcoef(f[ok], q[ok])[0, 1]), 3)}
    return res


def wilson(k, n, z=1.96):
    if n == 0:
        return [None, None]
    p = k / n
    centre = (p + z * z / (2 * n)) / (1 + z * z / n)
    demi = z * np.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / (1 + z * z / n)
    return [round(float(centre - demi), 3), round(float(centre + demi), 3)]


def alertes_test():
    R = json.loads((RAPPORTS / "evaluation" / "resultats_test.json").read_text(encoding="utf-8"))
    d = pd.read_csv(RAPPORTS / "evaluation" / "predictions_test_h3.csv", dtype={"mois_cible": str})
    seuil = R["validation"]["seuil_alerte_modele"][0]
    seuil_ref = R["validation"]["seuil_alerte_naive_corrigee"][0]
    evt = d["prix_cible"] * 100 > (100 + SEUIL_EVT) * d["p0"]
    regles = {"modele": d["prevision"] / d["p0"] - 1 > seuil,
              "naive_corrigee": d["naive_corrigee_saison"] / d["p0"] - 1 > seuil_ref,
              "hausse_mois_precedent": d["p0"] > d["p_moins1"],
              "soudure": d["mois_cible"].str[5:].astype(int).isin(SOUDURE)}
    out = {"seuil_modele": seuil, "evenements": int(evt.sum()),
           "evenements_par_mois": d[evt].groupby("mois_cible").size().astype(int).to_dict(),
           "mois_avec_hausses": int(d[evt]["mois_cible"].nunique())}
    for k, a in regles.items():
        vp, na = int((a & evt).sum()), int(a.sum())
        out[k] = {"vrais_positifs": vp, "alertes": na, "rappel": round(vp / evt.sum(), 3),
                  "precision": round(vp / na, 3) if na else None,
                  "ic95_rappel": wilson(vp, int(evt.sum())), "ic95_precision": wilson(vp, na)}
    meilleure = max(out[k]["precision"] for k in ("hausse_mois_precedent", "soudure"))
    out["precision_visee_test"] = round(2 * meilleure, 3)
    out["critere_metier_atteint_test"] = bool(out["modele"]["rappel"] >= 0.5 and out["modele"]["precision"] >= 2 * meilleure)
    cum = R["test_h3"]["alertes_cumul_2018_2026"]
    out["part_validation_dans_cumul"] = round(1 - out["evenements"] / cum["modele"]["evenements"], 3)
    return out


def biais_par_pli():
    v = pd.read_csv(RAPPORTS / "modelisation" / "predictions_validation_h3.csv", dtype={"mois_cible": str})
    out = {}
    for c in ("prevision", "naive", "naive_corrigee_saison"):
        out[c] = (v[c] - v["prix_cible"]).groupby(v["pli"]).mean().round(1).to_dict()
    out["variation_moyenne_reelle_%"] = (100 * (v["prix_cible"] / v["p0"] - 1)).groupby(v["pli"]).mean().round(1).to_dict()
    d = pd.read_csv(RAPPORTS / "evaluation" / "predictions_test_h3.csv")
    out["test_2025_2026"] = {c: round(float((d[c] - d["prix_cible"]).mean()), 1) for c in ("prevision", "naive", "naive_corrigee_saison")}
    out["test_variation_moyenne_reelle_%"] = round(float(100 * (d["prix_cible"] / d["p0"] - 1).mean()), 1)
    return out


def reglages():
    res = json.loads((RAPPORTS / "modelisation" / "resultats_validation.json").read_text(encoding="utf-8"))
    maes = [r["mae"] for r in res["h3"]["reglage"]]
    sc = pd.Series(res["h3"]["retenu"]["mae_cv"])
    return {"nombre": len(maes), "mae_min": min(maes), "mae_max": max(maes), "ecart": round(max(maes) - min(maes), 2),
            "ecart_type_entre_plis_retenu": round(float(sc.std(ddof=1)), 2)}


def main():
    retenus = pd.read_csv(RACINE / "data" / "processed" / "marches_retenus.csv")["market_id"].tolist()
    vf, gf = valeurs_figees(grille43(), retenus)
    sortie = {"valeurs_figees": vf, "ndorola": ndorola(gf), "correlation_marche_region": correlation_region(),
              "alertes_test_seul": alertes_test(), "biais_par_pli_h3": biais_par_pli(), "reglages_h3": reglages()}
    (RAPPORTS / "complements_retours.json").write_text(json.dumps(sortie, ensure_ascii=False, indent=1, default=float), encoding="utf-8")
    print(json.dumps(sortie, ensure_ascii=False, indent=1, default=float))


if __name__ == "__main__":
    main()
