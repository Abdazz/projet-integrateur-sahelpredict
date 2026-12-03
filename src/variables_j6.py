"""Nouvelles variables du jalon J6, motivées par l'analyse des erreurs du J5.

1. Pluie de la saison (CHIRPS, par province) : les plus fortes erreurs du J5 portent sur les cibles
   d'octobre à décembre 2025, quand la récolte a fait baisser les prix plus fort et plus tôt que la
   saisonnalité moyenne. Une bonne saison des pluies annonce une bonne récolte.
   Délai de publication : les valeurs définitives d'un mois paraissent vers le 13 ou le 23 du mois
   suivant ; la réunion de programmation a lieu au début du mois o + 2 (o = dernier mois de prix
   publié). Seule la pluie des mois <= o entre dans le modèle : elle est alors définitive.
     - pluie_saison : log((pluie + 10) / (normale + 10)) cumulée de mai au mois o (au plus octobre)
       pour la saison en cours ; de janvier à avril, la saison de l'année précédente ;
     - pluie_saison_prec : même anomalie pour la saison précédente (stocks reportés).
2. Prix des marchés voisins (les 3 marchés les plus proches, quelle que soit la région) :
     - ecart_voisins : log(p(o) / moyenne des prix connus des voisins en o) ;
     - var_voisins_3 : moyenne des variations log sur 3 mois des voisins.

Toutes ces variables sont connues au mois o. Le contrôle par troncature (notebook 04) le vérifie.
"""
import json
from pathlib import Path

import numpy as np
import pandas as pd
from matplotlib.path import Path as Chemin

import variables as V

RACINE = V.RACINE
PLUIE = RACINE / "data" / "raw" / "pluie" / "bfa-rainfall-subnat-full.csv"
LIMITES = RACINE / "data" / "raw" / "limites" / "bfa_admin2.geojson"
PROVINCES = RACINE / "data" / "processed" / "marches_provinces.csv"
LISSAGE_MM = 10.0
K_VOISINS = 3
NOUVELLES_PLUIE = ["pluie_saison", "pluie_saison_prec"]
NOUVELLES_VOISINS = ["ecart_voisins", "var_voisins_3"]


def provinces(df):
    """Province (code PCODE de 2018, celui des données de pluie) de chaque marché, par point dans polygone."""
    marches = df.groupby("market_id")[["marche", "latitude", "longitude"]].first()
    if PROVINCES.exists():
        p = pd.read_csv(PROVINCES).set_index("market_id")
        if set(marches.index) <= set(p.index):
            return p.loc[marches.index]
    geo = json.loads(LIMITES.read_text(encoding="utf-8"))
    formes = []
    for f in geo["features"]:
        g = f["geometry"]
        polys = [g["coordinates"]] if g["type"] == "Polygon" else g["coordinates"]
        for poly in polys:
            anneau = np.array(poly[0])
            formes.append((f["properties"]["adm2_pcode_old"], f["properties"]["adm2_name1"], Chemin(anneau), anneau.mean(axis=0)))
    lignes = []
    for mk, r in marches.iterrows():
        pt = (r["longitude"], r["latitude"])
        trouve = [(c, n) for c, n, chemin, _ in formes if chemin.contains_point(pt)]
        if not trouve:   # marché sur une limite : province du centre le plus proche
            c, n, _, _ = min(formes, key=lambda x: (x[3][0] - pt[0]) ** 2 + (x[3][1] - pt[1]) ** 2)
            trouve = [(c, n)]
        lignes.append({"market_id": mk, "marche": r["marche"], "pcode": trouve[0][0], "province": trouve[0][1]})
    p = pd.DataFrame(lignes).set_index("market_id")
    PROVINCES.parent.mkdir(parents=True, exist_ok=True)
    p.reset_index().to_csv(PROVINCES, index=False)
    return p


def pluie_mensuelle(chemin=PLUIE):
    """Pluie et normale mensuelles (mm) par province : somme des 3 décades, mois complets seulement."""
    p = pd.read_csv(chemin, usecols=["date", "adm_level", "PCODE", "rfh", "rfh_avg", "version"])
    p = p[(p["adm_level"] == 2) & (p["version"] == "final")]
    p["mois"] = p["date"].str[:7]
    m = p.groupby(["PCODE", "mois"]).agg(pluie=("rfh", "sum"), normale=("rfh_avg", "sum"), n=("rfh", "size"))
    return m[m["n"] == 3].drop(columns="n")


def anomalie(m, pcode, annee, dernier_mois):
    """log((pluie + 10) / (normale + 10)) cumulées de mai à dernier_mois (5 à 10) de l'année donnée."""
    mois = [f"{annee}-{k:02d}" for k in range(5, dernier_mois + 1)]
    try:
        x = m.loc[[(pcode, mo) for mo in mois]]
    except KeyError:
        return np.nan
    return float(np.log((x["pluie"].sum() + LISSAGE_MM) / (x["normale"].sum() + LISSAGE_MM)))


def variables_pluie(origines, pcodes, chemin=PLUIE):
    """Table (pcode, mois_origine) -> pluie_saison, pluie_saison_prec, à partir des seuls mois <= origine."""
    m = pluie_mensuelle(chemin)
    lignes = []
    for pc in pcodes:
        for o in origines:
            a, k = int(o[:4]), int(o[5:])
            if k >= 5:
                cour = anomalie(m, pc, a, min(k, 10))
                prec = anomalie(m, pc, a - 1, 10)
            else:
                cour = anomalie(m, pc, a - 1, 10)
                prec = anomalie(m, pc, a - 2, 10)
            lignes.append({"pcode": pc, "mois_origine": o, "pluie_saison": cour, "pluie_saison_prec": prec})
    return pd.DataFrame(lignes)


def voisins(df, k=K_VOISINS):
    """Les k marchés les plus proches de chaque marché (distance du grand cercle)."""
    c = df.groupby("market_id")[["latitude", "longitude"]].first()
    lat, lon = np.radians(c["latitude"].values), np.radians(c["longitude"].values)
    d = 2 * 6371 * np.arcsin(np.sqrt(np.sin((lat[:, None] - lat) / 2) ** 2 +
                                     np.cos(lat[:, None]) * np.cos(lat) * np.sin((lon[:, None] - lon) / 2) ** 2))
    np.fill_diagonal(d, np.inf)
    ids = c.index.to_numpy()
    return {mk: list(ids[np.argsort(d[i])[:k]]) for i, mk in enumerate(ids)}, \
           {mk: float(np.sort(d[i])[:k].mean()) for i, mk in enumerate(ids)}


def variables_voisins(df):
    """Table (market_id, cereale, mois_origine) -> ecart_voisins, var_voisins_3 (prix connus en o)."""
    _, connu = V.tableaux(df)
    lc = np.log(connu)
    vois, _ = voisins(df)
    blocs = []
    for (mk, c) in connu.columns:
        cols = [(v, c) for v in vois[mk] if (v, c) in connu.columns]
        moy = lc[cols].mean(axis=1)
        var = (lc[cols] - lc[cols].shift(3)).mean(axis=1)
        blocs.append(pd.DataFrame({"market_id": mk, "cereale": c, "mois_origine": connu.index,
                                   "ecart_voisins": (lc[(mk, c)] - moy).values, "var_voisins_3": var.values}))
    return pd.concat(blocs, ignore_index=True)


def construire(df, h, sans_cible=False, chemin_pluie=PLUIE, pluie=True):
    """Variables du J4 + pluie + voisins. Les lignes sont exactement celles de variables.construire :
    une valeur manquante des nouvelles variables est remplacée par 0 (pluie normale, voisins au même niveau).
    pluie=False (prototype : le modèle retenu n'utilise pas la pluie) évite de lire les fichiers CHIRPS."""
    X = V.construire(df, h, sans_cible=sans_cible)
    if pluie:
        prov = provinces(df)
        X["pcode"] = X["market_id"].map(prov["pcode"])
        pl = variables_pluie(sorted(X["mois_origine"].unique()), sorted(X["pcode"].unique()), chemin_pluie)
        X = X.merge(pl, on=["pcode", "mois_origine"], how="left")
    else:
        X["pluie_saison"] = X["pluie_saison_prec"] = np.nan
    X = X.merge(variables_voisins(df), on=["market_id", "cereale", "mois_origine"], how="left")
    X["pluie_connue"] = X["pluie_saison"].notna()
    for col in NOUVELLES_PLUIE + NOUVELLES_VOISINS:
        X[col] = X[col].fillna(0.0)
    return X
