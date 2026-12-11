"""Tests de la sélection du mois : ajout, modification, suppression, validation, caractère personnel."""
from sahelapi.modeles import Marche
from tests.conftest import connecter, creer_compte_actif

BASE = "/api/v1/selections"


def _marche(bd, nom="Boromo") -> int:
    return bd.query(Marche).filter(Marche.nom == nom).one().market_id


def test_ajout_modification_suppression(client_connecte, base_archives):
    mid = _marche(base_archives)
    chemin = f"{BASE}/2026-12/{mid}/mil"
    r = client_connecte.put(chemin, json={"note": "à vérifier"})
    assert r.status_code == 200
    assert r.json()["note"] == "à vérifier" and r.json()["marche"] == "Boromo" and r.json()["market_id"] == mid
    assert client_connecte.get(BASE).json() == [{"mois_reunion": "2026-12", "nombre": 1}]
    # mise à jour de la note, sans doublon
    assert client_connecte.put(chemin, json={"note": "vendre à prix social"}).status_code == 200
    liste = client_connecte.get(f"{BASE}/2026-12").json()
    assert len(liste) == 1 and liste[0]["note"] == "vendre à prix social"
    assert set(liste[0]) == {"market_id", "marche", "region", "cereale", "note", "ajoutee_le"}
    # la grille de réunion reflète la sélection
    lignes = client_connecte.get("/api/v1/reunions/2026-12").json()["lignes"]
    assert [(l["market_id"], l["cereale"]) for l in lignes if l["selectionnee"]] == [(mid, "mil")]
    assert client_connecte.delete(chemin).status_code == 204
    assert client_connecte.get(f"{BASE}/2026-12").json() == []
    assert client_connecte.get(BASE).json() == []
    assert client_connecte.delete(chemin).status_code == 204  # idempotent


def test_note_par_defaut_vide(client_connecte, base_archives):
    mid = _marche(base_archives)
    r = client_connecte.put(f"{BASE}/2026-12/{mid}/sorgho", json={})
    assert r.status_code == 200 and r.json()["note"] == ""


def test_note_limitee_a_500(client_connecte, base_archives):
    mid = _marche(base_archives)
    chemin = f"{BASE}/2026-12/{mid}/mil"
    assert client_connecte.put(chemin, json={"note": "x" * 501}).status_code == 422
    assert client_connecte.put(chemin, json={"note": "x" * 500}).status_code == 200


def test_entrees_invalides(client_connecte, base_archives):
    mid = _marche(base_archives)
    assert client_connecte.put(f"{BASE}/2026-12/999999/mil", json={"note": ""}).status_code == 404
    assert client_connecte.delete(f"{BASE}/2026-12/999999/mil").status_code == 404
    assert client_connecte.put(f"{BASE}/2026-12/{mid}/riz", json={"note": ""}).status_code == 422
    assert client_connecte.put(f"{BASE}/2026-13/{mid}/mil", json={"note": ""}).status_code == 422
    assert client_connecte.get(f"{BASE}/2026-1").status_code == 422


def test_selection_personnelle(client, base_archives, bd):
    mid = _marche(bd)
    creer_compte_actif(bd, "a@example.org")
    creer_compte_actif(bd, "b@example.org")
    connecter(client, "a@example.org")
    assert client.put(f"{BASE}/2026-12/{mid}/mil", json={"note": "privée"}).status_code == 200
    connecter(client, "b@example.org")
    assert client.get(BASE).json() == []
    assert client.get(f"{BASE}/2026-12").json() == []
    lignes = client.get("/api/v1/reunions/2026-12").json()["lignes"]
    assert not any(l["selectionnee"] for l in lignes)
    # B ne peut pas effacer la sélection de A, et la sienne est indépendante
    assert client.delete(f"{BASE}/2026-12/{mid}/mil").status_code == 204
    connecter(client, "a@example.org")
    assert len(client.get(f"{BASE}/2026-12").json()) == 1


def test_selections_exigent_une_session(client, base_archives):
    mid = _marche(base_archives)
    assert client.get(BASE).status_code == 401
    assert client.get(f"{BASE}/2026-12").status_code == 401
    assert client.put(f"{BASE}/2026-12/{mid}/mil", json={"note": ""}).status_code == 401
    assert client.delete(f"{BASE}/2026-12/{mid}/mil").status_code == 401


def test_modification_exige_l_origine(client_connecte, base_archives):
    mid = _marche(base_archives)
    r = client_connecte.put(f"{BASE}/2026-12/{mid}/mil", json={"note": ""},
                            headers={"Origin": "http://pirate.example"})
    assert r.status_code == 403
