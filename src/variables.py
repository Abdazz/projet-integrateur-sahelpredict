"""Construction des variables et des références (jalons J4 et J5).

Scénario réel (décidé au J2) : la réunion de programmation a lieu la première semaine du mois M
pour le mois M+1 ; le dernier mois publié par le PAM est alors M-2. L'origine o de la prévision est
ce dernier mois publié, la cible est le prix observé au mois o + h (h = 3 pour le cœur du projet,
h = 4 pour le second modèle). Toutes les variables ci-dessous sont connues au mois o.

Règles anti-fuite appliquées :
  - décalages calculés série par série (marché x céréale), sur le passé seulement ;
  - trous des entrées complétés par report de la dernière valeur connue (au plus 2 mois),
    jamais par interpolation, qui utiliserait le mois suivant ;
  - la cible est le prix observé (colonne prix), jamais une valeur complétée ou figée ;
  - les indices saisonniers de la référence sont appris sur les seules données connues
    avant la période évaluée.
"""
import os
from pathlib import Path

import numpy as np
import pandas as pd

RACINE = Path(__file__).resolve().parents[1]
PREPARE = Path(os.environ.get("SAHELPREDICT_PREPARE") or RACINE / "data" / "processed" / "prix_cereales_mensuels.csv")
CEREALES = ["mil", "sorgho", "mais"]
REPORT_MAX = 2          # report de la dernière valeur connue sur 2 mois au plus

NUMERIQUES = ["r1", "r3", "r6", "r12", "ecart_region", "ecart_national", "var_region_3",
              "rel_mil", "rel_sorgho", "rel_mais", "saison_an_passe", "mois_sin", "mois_cos"]
CATEGORIELLES = ["cereale", "region"]

DICTIONNAIRE = {
    "r1, r3, r6, r12": "log du prix connu en o divisé par le prix connu en o - k (k = 1, 3, 6, 12 mois)",
    "ecart_region": "log du prix en o divisé par le prix moyen de la même céréale dans la région en o",
    "ecart_national": "log du prix en o divisé par le prix moyen national de la céréale en o",
    "var_region_3": "log du prix moyen régional en o divisé par celui de o - 3",
    "rel_mil, rel_sorgho, rel_mais": "log du prix de chaque céréale du même marché en o divisé par le prix en o",
    "saison_an_passe": "log de p(o + h - 12) / p(o - 12) : évolution sur la même fenêtre l'an passé",
    "mois_sin, mois_cos": "mois de la cible (connu à l'avance), codé sur un cercle",
    "cereale, region": "catégories, codées en colonnes 0/1 dans le pipeline",
}


def mois_plus(mois, k):
    """Décale une série de chaînes AAAA-MM de k mois."""
    return pd.Series((pd.PeriodIndex(mois, freq="M") + k).astype(str), index=getattr(mois, "index", None))


def charger(chemin=PREPARE):
    return pd.read_csv(chemin, dtype={"mois": str})


def tableaux(df):
    """Tableaux larges (mois x série) : prix observé et prix connu (report limité)."""
    obs = df.pivot_table(index="mois", columns=["market_id", "cereale"], values="prix",
                         aggfunc="first", dropna=False).sort_index()
    connu = obs.ffill(limit=REPORT_MAX)
    return obs, connu


def construire(df, h, sans_cible=False):
    """Une ligne par origine o x marché x céréale, avec la cible y = log(p(o+h) / p(o)).
    sans_cible=True garde aussi les origines dont la cible n'est pas encore observée."""
    obs, connu = tableaux(df)
    infos = df.groupby("market_id")[["marche", "region"]].first()
    mois = obs.index.tolist()
    region_de = infos["region"]

    reg, nat = {}, {}
    for c in CEREALES:
        cols = [k for k in connu.columns if k[1] == c]
        sous = connu[cols]
        sous.columns = [region_de.loc[k[0]] for k in cols]
        reg[c] = sous.T.groupby(level=0).mean().T          # moyenne régionale des prix connus
        nat[c] = connu[cols].mean(axis=1)                   # moyenne nationale

    blocs = []
    for (mk, c) in connu.columns:
        s = connu[(mk, c)]
        r = region_de.loc[mk]
        bloc = pd.DataFrame({
            "mois_origine": mois, "market_id": mk, "marche": infos.loc[mk, "marche"],
            "region": r, "cereale": c,
            "p0": s.values,
            "p_moins1": s.shift(1).values,
            "r1": np.log(s / s.shift(1)).values,
            "r3": np.log(s / s.shift(3)).values,
            "r6": np.log(s / s.shift(6)).values,
            "r12": np.log(s / s.shift(12)).values,
            "ecart_region": np.log(s / reg[c][r]).values,
            "ecart_national": np.log(s / nat[c]).values,
            "var_region_3": np.log(reg[c][r] / reg[c][r].shift(3)).values,
            "saison_an_passe": np.log(s.shift(12 - h) / s.shift(12)).values,
            "p_saisonniere": s.shift(12 - h).values,
            "prix_cible": obs[(mk, c)].shift(-h).values,
        })
        for c2 in CEREALES:
            bloc[f"rel_{c2}"] = np.log(connu[(mk, c2)] / s).values
        blocs.append(bloc)
    X = pd.concat(blocs, ignore_index=True)
    X["h"] = h
    X["mois_cible"] = mois_plus(X["mois_origine"], h)
    m = X["mois_cible"].str[5:].astype(int)
    X["mois_sin"] = np.sin(2 * np.pi * m / 12)
    X["mois_cos"] = np.cos(2 * np.pi * m / 12)
    X["y"] = np.log(X["prix_cible"] / X["p0"])
    # Lignes utilisables : prix connu à l'origine, cible observée, historique d'un an disponible
    garde = X["p0"].notna() & X[NUMERIQUES].notna().all(axis=1)
    if not sans_cible:
        garde &= X["prix_cible"].notna()
    return X[garde].reset_index(drop=True)


def indices_saisonniers(df, fin):
    """Indice multiplicatif par céréale et mois (prix / moyenne mobile centrée 2 x 12),
    appris sur les seuls mois <= fin (pas de fuite vers la période évaluée)."""
    obs, _ = tableaux(df)
    obs = obs[obs.index <= fin]
    poids = np.r_[0.5, np.ones(11), 0.5] / 12
    mm = obs.rolling(13, center=True).apply(lambda v: float(np.dot(v, poids)), raw=True)
    ratio = (obs / mm).stack(level=[0, 1], future_stack=True).dropna().rename("ratio").reset_index()
    ratio["m"] = ratio["mois"].str[5:].astype(int)
    return ratio.groupby(["cereale", "m"])["ratio"].mean()


def references(X, df, fin_apprentissage):
    """Trois références calculées sur exactement les mêmes lignes que les modèles."""
    S = indices_saisonniers(df, fin_apprentissage)
    mo = X["mois_origine"].str[5:].astype(int)
    mc = X["mois_cible"].str[5:].astype(int)
    s_cible = S.reindex(pd.MultiIndex.from_arrays([X["cereale"], mc])).values
    s_orig = S.reindex(pd.MultiIndex.from_arrays([X["cereale"], mo])).values
    return pd.DataFrame({
        "naive": X["p0"].values,
        "saisonniere": X["p_saisonniere"].values,
        "naive_corrigee_saison": X["p0"].values * s_cible / s_orig,
    }, index=X.index)


def ajouter_saison(X, df, fin_apprentissage):
    """Ajoute ref_saison = log(S(c, mois cible) / S(c, mois origine)), avec des indices appris sur
    les mois <= fin_apprentissage : la correction saisonnière de la meilleure référence."""
    S = indices_saisonniers(df, fin_apprentissage)
    mo = X["mois_origine"].str[5:].astype(int)
    mc = X["mois_cible"].str[5:].astype(int)
    s_cible = S.reindex(pd.MultiIndex.from_arrays([X["cereale"], mc])).values
    s_orig = S.reindex(pd.MultiIndex.from_arrays([X["cereale"], mo])).values
    return X.assign(ref_saison=np.log(s_cible / s_orig))


def fenetres(premiere=2018, derniere=2024):
    """Fenêtres annuelles de cibles d'octobre à septembre (2018-2019 à 2024-2025)."""
    return {f"{a}-{a + 1}": (f"{a}-10", f"{a + 1}-09") for a in range(premiere, derniere + 1)}


FENETRE_TEST = ("2025-10", "2026-09")
