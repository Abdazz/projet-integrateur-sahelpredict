"""Jalon J7 : charge les modèles livrés et prévoit, après avoir vérifié la demande.

Une prévision porte sur un marché, une céréale et un mois d'origine o (dernier mois publié par le PAM).
Les variables sont calculées par la même fonction qu'à l'entraînement (variables_j6.construire) : aucune
divergence possible entre entraînement et production (test tests/test_prototype.py).

Règle d'horizon (J2) : la réunion de programmation a lieu au début du mois M pour décider du mois M + 1 ;
h = (M + 1) - o. h = 3 ou 4 : prévision ; h <= 2 : non couvert ; h >= 5 : « données trop anciennes ».
"""
import json
import sys
from functools import lru_cache
from pathlib import Path

import joblib
import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
import variables as V  # noqa: E402
import variables_j6 as W  # noqa: E402

MODELES = V.RACINE / "modeles"
HORIZONS = (3, 4)
PRIX_MIN, PRIX_MAX = 30, 2000          # bornes plausibles d'un prix de détail de céréale (FCFA/kg)
SYNONYMES = {"maïs": "mais", "mais": "mais", "mil": "mil", "sorgho": "sorgho"}


class EntreeInvalide(ValueError):
    """Demande impossible à traiter (marché inconnu, mois mal écrit, données trop anciennes...)."""


def fiche():
    return json.loads((MODELES / "fiche_modele.json").read_text(encoding="utf-8"))


@lru_cache(maxsize=1)
def donnees():
    return V.charger()


@lru_cache(maxsize=2)
def modele(h):
    """Charge un modèle produit par src/entrainer.py. joblib s'appuie sur pickle, qui peut exécuter du code :
    on ne charge donc que nos propres fichiers, après avoir vérifié leur empreinte SHA-256 inscrite dans la fiche."""
    import hashlib
    chemin = MODELES / f"modele_h{h}.joblib"
    attendu = fiche().get("fichiers_modeles_sha256", {}).get(chemin.name)
    if attendu != hashlib.sha256(chemin.read_bytes()).hexdigest():
        raise RuntimeError(f"Empreinte de {chemin.name} différente de celle de la fiche : relancer python src/entrainer.py")
    return joblib.load(chemin)


@lru_cache(maxsize=2)
def table_variables(h):
    """Variables de toutes les origines connues (y compris celles dont la cible n'est pas encore publiée)."""
    return W.construire(donnees(), h, sans_cible=True, pluie=False).set_index(["mois_origine", "market_id", "cereale"])


def marches():
    infos = donnees().groupby("market_id")[["marche", "region"]].first().reset_index()
    return infos.sort_values(["region", "marche"]).reset_index(drop=True)


def dernier_mois_publie():
    return str(donnees()["mois"].max())


def mois_valide(m):
    try:
        p = pd.Period(str(m), freq="M")
    except (ValueError, TypeError):
        raise EntreeInvalide(f"Mois mal écrit : {m!r} (format attendu AAAA-MM)")
    if str(p) != str(m) or not 2015 <= p.year <= 2100:
        raise EntreeInvalide(f"Mois mal écrit : {m!r} (format attendu AAAA-MM)")
    return str(p)


def ecart_mois(a, b):
    """Nombre de mois de a à b (b - a)."""
    return (pd.Period(b, freq="M") - pd.Period(a, freq="M")).n


def horizon_reunion(mois_reunion, mois_origine=None):
    """Horizon h pour une réunion tenue au mois M (cible M + 1) avec le dernier mois publié o."""
    o = mois_origine or dernier_mois_publie()
    cible = str(pd.Period(mois_valide(mois_reunion), freq="M") + 1)
    h = ecart_mois(o, cible)
    if h >= 5:
        raise EntreeInvalide(f"Données trop anciennes : le dernier mois publié ({o}) précède de {h} mois le mois "
                             f"à programmer ({cible}). Pas de prévision au-delà de 4 mois.")
    if h <= 2:
        raise EntreeInvalide(f"Horizon de {h} mois non couvert : les modèles sont entraînés à 3 et 4 mois.")
    return h, o, cible


def identifier_marche(marche):
    m = marches()
    if isinstance(marche, (int, np.integer)) or str(marche).isdigit():
        trouve = m[m["market_id"] == int(marche)]
    else:
        trouve = m[m["marche"].str.casefold() == str(marche).strip().casefold()]
    if trouve.empty:
        raise EntreeInvalide(f"Marché inconnu ou non couvert : {marche!r} (voir la liste des 40 marchés)")
    return trouve.iloc[0]


def appliquer(M, x):
    """Prévision combinée, intervalle à 80 % et alerte pour des lignes de variables x (même index)."""
    x = x.copy()
    mo = x["mois_origine"].str[5:].astype(int).values
    mc = x["mois_cible"].str[5:].astype(int).values
    S = M["indices_saisonniers"]
    s_c = S.reindex(pd.MultiIndex.from_arrays([x["cereale"], mc])).values
    s_o = S.reindex(pd.MultiIndex.from_arrays([x["cereale"], mo])).values
    x["ref_saison"] = np.log(s_c / s_o)
    naive_corrigee = x["p0"] * np.exp(x["ref_saison"])
    modele_seul = x["p0"] * np.exp(x["ref_saison"] + M["pipeline"].predict(x))
    prevision = (modele_seul + naive_corrigee) / 2
    q = pd.DataFrame(M["quantiles_erreur_log_80"]).T.astype(float).loc[x["cereale"]]
    return pd.DataFrame({
        "prevision": prevision.values,
        "borne_basse": (prevision * np.exp(q["0.1"].values)).values,
        "borne_haute": (prevision * np.exp(q["0.9"].values)).values,
        "variation_prevue": (prevision / x["p0"] - 1).values,
        "alerte": (prevision / x["p0"] - 1 > M["seuil_alerte"]).values,
        "naive_corrigee": naive_corrigee.values, "naive": x["p0"].values, "modele_seul": modele_seul.values,
    }, index=x.index)


def predire(marche, cereale, mois_reunion=None, mois_origine=None, h=None):
    """Prévision pour un marché et une céréale.

    - mois_reunion (AAAA-MM) : mois de la réunion ; l'horizon est déduit du dernier mois publié (règle du J2) ;
    - sinon mois_origine (par défaut le dernier mois publié) et h (3 par défaut).
    """
    c = SYNONYMES.get(str(cereale).strip().casefold())
    if c is None:
        raise EntreeInvalide(f"Céréale inconnue : {cereale!r} (mil, sorgho ou maïs)")
    mk = identifier_marche(marche)
    if mois_origine is not None:
        mois_origine = mois_valide(mois_origine)
        if mois_origine > dernier_mois_publie():
            raise EntreeInvalide(f"Mois d'origine {mois_origine} postérieur au dernier mois publié ({dernier_mois_publie()})")
    if mois_reunion is not None:
        h, o, _ = horizon_reunion(mois_reunion, mois_origine)
    else:
        h = 3 if h is None else int(h)
        if h not in HORIZONS:
            raise EntreeInvalide(f"Horizon {h} non couvert : 3 ou 4 mois")
        o = mois_origine or dernier_mois_publie()
    T = table_variables(h)
    cle = (o, int(mk["market_id"]), c)
    if cle not in T.index:
        raise EntreeInvalide(f"Pas de prix connu pour {mk['marche']} ({c}) en {o} ni dans les 2 mois précédents, "
                             "ou historique d'un an incomplet : pas de prévision")
    x = T.loc[[cle]].reset_index()
    if not PRIX_MIN <= float(x["p0"].iloc[0]) <= PRIX_MAX:
        raise EntreeInvalide(f"Dernier prix hors des bornes plausibles : {x['p0'].iloc[0]}")
    r = appliquer(modele(h), x).iloc[0]
    obs = donnees()
    reporte = obs[(obs["market_id"] == cle[1]) & (obs["cereale"] == c) & (obs["mois"] == o)]["prix"].isna().all()
    return {"marche": mk["marche"], "region": mk["region"], "cereale": c, "mois_origine": o,
            "mois_cible": x["mois_cible"].iloc[0], "horizon_mois": h,
            "dernier_prix": round(float(x["p0"].iloc[0]), 1), "prix_reporte": bool(reporte),
            "prevision": round(float(r["prevision"]), 1),
            "intervalle_80": [round(float(r["borne_basse"]), 1), round(float(r["borne_haute"]), 1)],
            "variation_prevue_pct": round(100 * float(r["variation_prevue"]), 1),
            "alerte_hausse": bool(r["alerte"]),
            "naive_corrigee": round(float(r["naive_corrigee"]), 1), "naive": round(float(r["naive"]), 1),
            "version_modele": modele(h)["version"]}


def tableau(mois_reunion=None, h=3, mois_origine=None):
    """Prévisions de tous les marchés et céréales pour une même origine (vue de la réunion)."""
    if mois_reunion is not None:
        h, o, _ = horizon_reunion(mois_reunion, mois_origine)
    else:
        if h not in HORIZONS:
            raise EntreeInvalide(f"Horizon {h} non couvert : 3 ou 4 mois")
        o = mois_valide(mois_origine) if mois_origine else dernier_mois_publie()
    T = table_variables(h)
    x = T.xs(o, level="mois_origine", drop_level=False).reset_index() if o in T.index.get_level_values(0) else None
    if x is None or x.empty:
        raise EntreeInvalide(f"Aucune variable disponible pour l'origine {o}")
    r = appliquer(modele(h), x).reset_index(drop=True)
    out = pd.concat([x[["mois_origine", "mois_cible", "market_id", "marche", "region", "cereale", "p0"]].reset_index(drop=True), r], axis=1)
    out["horizon_mois"] = h
    return out.rename(columns={"p0": "dernier_prix"})
