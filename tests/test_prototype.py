"""Tests du prototype (jalon J7). Lancer depuis la racine du dépôt : python -m pytest"""
import hashlib

import numpy as np
import pandas as pd
import pytest
from fastapi.testclient import TestClient

import predire as P
import variables as V
import variables_j6 as W
from api import app

CLIENT = TestClient(app)


def test_memes_variables_a_l_entrainement_et_en_production():
    """Une ligne servie par le prototype a exactement les variables de la ligne d'entraînement correspondante."""
    M = P.modele(3)
    app_ = W.construire(P.donnees(), 3, pluie=False)
    app_ = app_[app_["mois_cible"] <= M["fin_apprentissage"]]
    ref = V.ajouter_saison(app_, P.donnees(), M["fin_apprentissage"]).set_index(["mois_origine", "market_id", "cereale"])
    prod = P.table_variables(3)
    commun = ref.index.intersection(prod.index)
    assert len(commun) == len(ref)
    cols = M["variables"] + ["p0"]
    assert np.abs(ref.loc[commun, cols].values - prod.loc[commun, cols].values).max() < 1e-12
    # la correction saisonnière recalculée en production est celle de l'entraînement
    x = prod.loc[commun[-200:]].reset_index()
    r = P.appliquer(M, x)
    attendu = x["p0"].values * np.exp(ref.loc[commun[-200:], "ref_saison"].values)
    assert np.allclose(r["naive_corrigee"].values, attendu)


def test_pas_de_fuite_par_troncature():
    """Les variables d'une origine o ne changent pas si l'on coupe les données après o."""
    o = "2024-08"
    d = P.donnees()
    coupe = W.construire(d[d["mois"] <= o], 3, sans_cible=True, pluie=False).set_index(["mois_origine", "market_id", "cereale"])
    tout = P.table_variables(3)
    a, b = coupe.xs(o, drop_level=False), tout.xs(o, drop_level=False)
    cols = V.NUMERIQUES + W.NOUVELLES_VOISINS + ["p0"]
    assert len(a) == len(b) and np.abs(a[cols].values - b.loc[a.index, cols].values).max() == 0


def test_prevision_plausible_avec_intervalle():
    r = P.predire("Kaya", "mil")
    assert 50 < r["prevision"] < 1000
    assert r["intervalle_80"][0] < r["prevision"] < r["intervalle_80"][1]
    assert r["horizon_mois"] == 3 and r["mois_origine"] == P.dernier_mois_publie()


def test_prevision_reproductible_et_combinaison():
    assert P.predire("Banfora", "mais", h=4) == P.predire("Banfora", "mais", h=4)
    T = P.tableau(h=3)
    assert np.allclose(T["prevision"], (T["modele_seul"] + T["naive_corrigee"]) / 2)
    assert len(T) > 100 and T["prevision"].notna().all()


def test_regle_d_horizon():
    o = P.dernier_mois_publie()
    m = pd.Period(o, freq="M")
    assert P.horizon_reunion(str(m + 2))[0] == 3
    assert P.horizon_reunion(str(m + 3))[0] == 4
    with pytest.raises(P.EntreeInvalide, match="trop anciennes"):
        P.horizon_reunion(str(m + 4))
    with pytest.raises(P.EntreeInvalide):
        P.horizon_reunion(str(m + 1))


@pytest.mark.parametrize("args", [
    {"marche": "Dori", "cereale": "mil"},                      # marché écarté (prix figés)
    {"marche": "Kaya", "cereale": "riz"},                      # céréale hors périmètre
    {"marche": "Kaya", "cereale": "mil", "mois_reunion": "2026-13"},
    {"marche": "Kaya", "cereale": "mil", "h": 6},
    {"marche": "Kaya", "cereale": "mil", "mois_origine": "2099-01"},
])
def test_entrees_refusees(args):
    with pytest.raises(P.EntreeInvalide):
        P.predire(**args)


def test_api(monkeypatch):
    assert CLIENT.get("/sante").json()["etat"] == "ok"
    demande = {"marche": "Kaya", "cereale": "maïs"}
    monkeypatch.delenv("SAHELPREDICT_CLE_API", raising=False)
    assert CLIENT.post("/predire", json=demande).status_code == 503      # aucun accès sans clé configurée
    monkeypatch.setenv("SAHELPREDICT_CLE_API", "cle-de-test")
    assert CLIENT.post("/predire", json=demande).status_code == 401      # clé absente
    assert CLIENT.post("/predire", json=demande, headers={"X-Cle-API": "mauvaise"}).status_code == 401
    assert CLIENT.get("/marches").status_code == 401
    cle = {"X-Cle-API": "cle-de-test"}
    r = CLIENT.post("/predire", json=demande, headers=cle)
    assert r.status_code == 200 and {"prevision", "intervalle_80", "alerte_hausse"} <= set(r.json())
    assert CLIENT.post("/predire", json={"marche": "Dori", "cereale": "mil"}, headers=cle).status_code == 422
    assert CLIENT.post("/predire", json={"marche": "Kaya", "cereale": "riz"}, headers=cle).status_code == 422


def test_fiche_et_empreintes():
    f = P.fiche()
    assert f["donnees"]["sha256"] == hashlib.sha256(V.PREPARE.read_bytes()).hexdigest()
    for nom, h in f["fichiers_modeles_sha256"].items():
        assert hashlib.sha256((P.MODELES / nom).read_bytes()).hexdigest() == h
    assert f["apprentissage"]["cibles_jusqu_a"] == "2026-09"


def test_interface_protegee_et_message_donnees_trop_anciennes():
    from streamlit.testing.v1 import AppTest
    at = AppTest.from_file(str(V.RACINE / "app" / "interface.py"), default_timeout=120)
    at.secrets["mot_de_passe"] = "essai"
    at.run()
    assert not at.metric                       # rien n'est affiché avant le mot de passe
    at.text_input[0].input("essai").run()
    assert not at.exception and len(at.metric) == 4
    o = pd.Period(P.dernier_mois_publie(), freq="M")
    at.sidebar.text_input[0].input(str(o + 5)).run()
    assert any("trop anciennes" in e.value for e in at.error)
