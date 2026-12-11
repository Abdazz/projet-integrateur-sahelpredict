"""Tests des contrôles de qualité (fonctions pures, petits DataFrames)."""
from datetime import date

import pandas as pd

from sahelapi.confiance import NBSP
from taches import charger_donnees, controles_qualite as cq


def prep(lignes):
    """lignes : (mois, market_id, cereale, prix, fige)."""
    return pd.DataFrame([{"mois": m, "market_id": i, "marche": f"M{i}", "cereale": c, "prix": p, "fige": f}
                         for m, i, c, p, f in lignes])


def test_nouveau_mois():
    p = prep([("2026-10", 1, "mil", 200.0, False)])
    c = cq.nouveau_mois(p, "2026-10")
    assert c.niveau == "bloquant" and c.code == "nouveau_mois" and c.libelle == "Nouveau mois de données"
    assert c.message == f"Aucun mois plus récent que le dernier publié (2026-10){NBSP}: rien à publier."
    assert cq.nouveau_mois(prep([("2026-11", 1, "mil", 1.0, False)]), "2026-10").niveau == "ok"
    assert cq.nouveau_mois(p, None).niveau == "ok"


def test_marches_retenus():
    c = cq.marches_retenus({1, 2}, {1, 2, 3}, {3: "Dori"})
    assert c.niveau == "bloquant"
    assert c.message == (f"1 marché(s) retenu(s) absent(s) des données nettoyées{NBSP}: Dori. "
                         "Examen par l'équipe nécessaire.")
    assert cq.marches_retenus({1, 2, 3}, {1, 2}, {}).niveau == "ok"


def test_valeurs_figees_nouvelles_seulement():
    p = prep([("2026-09", 1, "mil", 200.0, True), ("2026-10", 1, "mil", 200.0, True)])
    existants = pd.DataFrame([{"market_id": 1, "cereale": "mil", "mois": m, "fige": True} for m in ("2026-09", "2026-10")])
    assert cq.valeurs_figees(p, existants).niveau == "ok"
    p2 = prep([("2026-10", 1, "mil", 200.0, True), ("2026-11", 1, "mil", 200.0, True)])
    c = cq.valeurs_figees(p2, existants)
    assert c.niveau == "attention" and len(c.details) == 1
    assert c.details[0] == {"market_id": 1, "marche": "M1", "cereale": "mil", "mois": "2026-11"}
    # figée dans le fichier, non figée en base : nouvelle aussi
    existants.loc[:, "fige"] = False
    assert len(cq.valeurs_figees(p2, existants).details) == 2


def test_sans_prix_deux_mois():
    p = prep([("2026-08", 1, "mil", 200.0, False), ("2026-09", 1, "mil", None, False), ("2026-10", 1, "mil", None, False),
              ("2026-08", 2, "mil", 200.0, False), ("2026-09", 2, "mil", None, False), ("2026-10", 2, "mil", 210.0, False)])
    c = cq.sans_prix(p)
    assert c.niveau == "attention"
    assert [(d["market_id"], d["cereale"]) for d in c.details] == [(1, "mil")]
    assert cq.sans_prix(p, mois_requis=1).details[0]["market_id"] == 1
    assert cq.sans_prix(p[p.market_id == 2]).niveau == "ok"


def test_retard():
    c = cq.retard("2026-08", date(2026, 12, 11))
    assert c.niveau == "attention"
    assert c.message == (f"Retard de publication{NBSP}: horizon de 5 mois pour la réunion de 2026-12{NBSP}; "
                         f"affichage bloqué{NBSP}: données trop anciennes.")
    c = cq.retard("2026-10", date(2026, 12, 11))
    assert c.niveau == "ok" and c.message == "Horizon de 3 mois pour la réunion de 2026-12."


def _table(n_nouvelle, hors):
    ap = pd.DataFrame({"mois_origine": [f"{2018 + i // 12}-{i % 12 + 1:02d}" for i in range(100)],
                       "market_id": 1, "cereale": "mil", "x": [float(i) for i in range(100)]})
    # origines 2018-01 à 2026-04 (cible + 3 <= 2026-09) : 100 lignes sur 100 mois
    no = pd.DataFrame({"mois_origine": "2026-07", "market_id": list(range(10, 10 + n_nouvelle)), "cereale": "mil",
                       "x": [500.0] * hors + [50.0] * (n_nouvelle - hors)})
    return pd.concat([ap, no]).set_index(["mois_origine", "market_id", "cereale"])


def test_derive():
    c = cq.derive(_table(10, 2), ["x"], "2026-07", "2026-09", 3)
    assert c.niveau == "attention" and c.code == "derive"
    assert c.message.startswith(f"20,0{NBSP}% des lignes")
    assert c.details == [{"variable": "x", "nombre": 2}]
    assert cq.derive(_table(10, 1), ["x"], "2026-07", "2026-09", 3).niveau == "ok"
    assert c.valeur == float(c.message.split(NBSP)[0].replace(",", "."))  # la part chiffrée est portée par le contrôle
    # une origine dont la cible dépasse la fin d'apprentissage (2026-08 + 3 > 2026-09) ne fixe pas les bornes
    t = _table(10, 2)
    t.loc[("2026-08", 99, "mil"), :] = 1e6
    t.loc[("2026-08", 98, "mil"), :] = 1e6
    assert cq.derive(t, ["x"], "2026-07", "2026-09", 3).message.startswith(f"20,0{NBSP}% des lignes")


def test_derive_non_evaluable():
    non_evaluable = cq.derive(_table(10, 0).iloc[100:], ["x"], "2026-07", "2026-09", 3)
    assert non_evaluable.niveau == "attention" and non_evaluable.valeur is None


def test_revisions():
    p = prep([("2026-09", 1, "mil", 210.0, False), ("2026-10", 1, "mil", 220.0, False), ("2026-10", 2, "mil", 230.0, False)])
    existants = pd.DataFrame([
        {"market_id": 1, "cereale": "mil", "mois": "2026-09", "prix": 200.0},
        {"market_id": 1, "cereale": "mil", "mois": "2026-10", "prix": 220.0},
        {"market_id": 2, "cereale": "mil", "mois": "2026-10", "prix": None},  # nul en base : pas une révision
    ])
    c = cq.revisions(p, existants)
    assert c.niveau == "attention"
    assert c.details == [{"market_id": 1, "marche": "M1", "cereale": "mil", "mois": "2026-09", "ancien": 200.0, "nouveau": 210.0}]
    assert cq.revisions(p.iloc[1:2], existants).niveau == "ok"
    assert charger_donnees.est_revision(None, 5.0) is False and charger_donnees.est_revision(5.0, None) is True


def test_selection_actuelle():
    noms = {1: "A", 2: "B", 3: "C"}
    c = cq.selection_actuelle({1, 2}, {1, 3}, noms)
    assert c.niveau == "attention" and "B" in c.message
    assert {d["marche"]: d["mention"] for d in c.details}["C"] == "non ajouté"
    c = cq.selection_actuelle({1, 2}, {1, 2, 3}, noms)
    assert c.niveau == "ok" and [d["mention"] for d in c.details] == ["non ajouté"]


def test_rapport_niveau_le_plus_grave():
    a = cq._controle("revisions", "attention", "x")
    b = cq._controle("nouveau_mois", "bloquant", "y")
    o = cq._controle("retard", "ok", "z")
    r = cq.rapport([a, o, b])
    assert r["niveau"] == "bloquant"
    assert [c["code"] for c in r["controles"]] == ["nouveau_mois", "retard", "revisions"]
    assert cq.rapport([o])["niveau"] == "ok" and cq.rapport([a, o])["niveau"] == "attention"
    assert cq.rapport([])["niveau"] == "ok"
