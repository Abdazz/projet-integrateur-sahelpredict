"""Journal d'audit : enregistrement, refus des secrets, consultation filtrée, purge, routes réservées."""
import json
from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import select

from sahelapi import audit, db
from sahelapi.modeles import ACTIONS_JOURNAL, Compte, EntreeJournal
from taches import purger

from conftest import connecter, creer_compte_actif

DEMANDE = {
    "courriel": "nouveau@ong.org", "nom": "Nou Veau", "organisation": "ONG", "fonction": "Analyste",
    "motif": "Suivi des marchés",
}


def entrees(bd, action):
    bd.expire_all()
    return list(bd.execute(select(EntreeJournal).where(EntreeJournal.action == action)).scalars())


def test_actions_identiques_au_modele():
    assert audit.ACTIONS is ACTIONS_JOURNAL and len(audit.ACTIONS) == 14


def test_connexion_reussie_journalisee(client, bd, ip_client):
    compte = creer_compte_actif(bd, "ana@ong.org")
    assert connecter(client, "ana@ong.org").status_code == 200
    (e,) = entrees(bd, "connexion_reussie")
    assert e.acteur_id == compte.id and e.ip == "10.0.0.1" and e.details == {}


def test_connexion_echouee_sans_mot_de_passe(client, bd):
    creer_compte_actif(bd, "ana@ong.org")
    client.post("/api/v1/auth/connexion", json={"courriel": " Ana@ONG.org ", "mot_de_passe": "secret-tres-particulier"})
    e = bd.query(EntreeJournal).filter_by(action="connexion_echouee").one()
    assert e.details == {"courriel": "ana@ong.org", "motif": "identifiants"}
    tout = json.dumps([x.details for x in bd.query(EntreeJournal)]) + str(e.cible)
    assert "secret-tres-particulier" not in tout


def test_connexion_echouee_motifs(client, bd):
    inconnu = client.post("/api/v1/auth/connexion", json={"courriel": "x@ong.org", "mot_de_passe": "n'importe-quoi-12"})
    attente = creer_compte_actif(bd, "att@ong.org", statut="en_attente")
    inactif = creer_compte_actif(bd, "off@ong.org", statut="desactive")
    assert inconnu.status_code == 401
    assert connecter(client, "att@ong.org").status_code == 403
    assert connecter(client, "off@ong.org").status_code == 403
    par_courriel = {e.details["courriel"]: e for e in entrees(bd, "connexion_echouee")}
    assert par_courriel["x@ong.org"].acteur_id is None and par_courriel["x@ong.org"].details["motif"] == "identifiants"
    assert par_courriel["att@ong.org"].acteur_id == attente.id and par_courriel["att@ong.org"].details["motif"] == "en_attente"
    assert par_courriel["off@ong.org"].acteur_id == inactif.id and par_courriel["off@ong.org"].details["motif"] == "inactif"


def test_pas_d_entree_pour_429(client, bd):
    creer_compte_actif(bd, "ana@ong.org")
    for _ in range(5):
        assert connecter(client, "ana@ong.org", "mauvais-mot-de-passe-1").status_code == 401
    assert connecter(client, "ana@ong.org", "mauvais-mot-de-passe-1").status_code == 429
    assert len(entrees(bd, "connexion_echouee")) == 5


def test_journaliser_refuse_une_action_inconnue(bd):
    with pytest.raises(ValueError):
        audit.journaliser(bd, "action_inventee")


def test_journaliser_refuse_les_secrets(bd):
    with pytest.raises(ValueError):
        audit.journaliser(bd, "connexion_echouee", details={"contexte": {"mot_de_passe": "x"}})
    with pytest.raises(ValueError):
        audit.journaliser(bd, "connexion_echouee", details={"liste": [{"Token": "x"}]})


def test_journaliser_ne_valide_pas(bd):
    audit.journaliser(bd, "demande_acces", cible="compte:1")
    bd.rollback()
    assert bd.query(EntreeJournal).count() == 0


def test_demande_acces_journalisee_une_fois(client, bd, ip_client):
    assert client.post("/api/v1/auth/demande-acces", json=DEMANDE).status_code == 202
    assert client.post("/api/v1/auth/demande-acces", json=DEMANDE).status_code == 202
    (e,) = entrees(bd, "demande_acces")
    compte = bd.query(Compte).filter_by(courriel="nouveau@ong.org").one()
    assert e.cible == f"compte:{compte.id}" and e.details == {} and e.ip == "10.0.0.1"
    assert "nouveau@ong.org" not in json.dumps(e.details) + e.cible


def test_deconnexion_partout_et_reinitialisation_journalisees(client, bd):
    from sahelapi import securite
    from datetime import timedelta as td

    compte = creer_compte_actif(bd, "ana@ong.org")
    connecter(client, "ana@ong.org")
    assert client.post("/api/v1/auth/deconnexion-partout").status_code == 204
    (e,) = entrees(bd, "deconnexion_partout")
    assert e.acteur_id == compte.id

    jeton = securite.creer_jeton_reinitialisation(bd, compte.id, td(hours=1))
    bd.commit()
    r = client.post("/api/v1/auth/reinitialiser", json={"jeton": jeton, "mot_de_passe": "nouveau-mot-de-passe-9"})
    assert r.status_code == 204
    (e,) = entrees(bd, "mot_de_passe_reinitialise")
    assert e.acteur_id == compte.id
    assert "nouveau-mot-de-passe-9" not in json.dumps(e.details)


def test_purge_du_journal(bd):
    maintenant = datetime.now(UTC)
    bd.add_all([
        EntreeJournal(action="connexion_reussie", le=maintenant - timedelta(days=366)),
        EntreeJournal(action="connexion_reussie", le=maintenant - timedelta(days=364)),
    ])
    bd.commit()
    assert purger.purger(bd)["journal"] == 1
    assert bd.query(EntreeJournal).count() == 1


def _semer(bd):
    base = datetime(2026, 12, 1, 12, 0, tzinfo=UTC)
    ana = creer_compte_actif(bd, "ana@ong.org", nom="Ana Test")
    bob = creer_compte_actif(bd, "bob@ong.org", nom="Bob Autre")
    for i in range(60):
        bd.add(EntreeJournal(
            le=base + timedelta(minutes=i), acteur_id=ana.id if i < 55 else bob.id,
            action="compte_valide" if i % 10 == 0 else "connexion_reussie", cible=f"compte:{i}",
        ))
    bd.commit()
    return ana, bob


def _admin(client, bd):
    creer_compte_actif(bd, "admin@ong.org", role="administrateur", nom="Adam Min")
    assert connecter(client, "admin@ong.org").status_code == 200


def test_journal_pagine_et_filtre(client, bd):
    ana, bob = _semer(bd)
    _admin(client, bd)  # la connexion ajoute une entrée : on la compte à part
    total = 61
    p1 = client.get("/api/v1/admin/journal").json()
    assert (p1["total"], p1["page"], p1["par_page"], len(p1["elements"])) == (total, 1, 50, 50)
    assert [a["valeur"] for a in p1["actions"]] == list(ACTIONS_JOURNAL)
    assert p1["actions"][0]["libelle"] == "Connexion réussie"
    lignes = [e["le"] for e in p1["elements"]]
    assert lignes == sorted(lignes, reverse=True)
    assert len(client.get("/api/v1/admin/journal?page=2").json()["elements"]) == 11
    v = client.get("/api/v1/admin/journal?action=compte_valide").json()
    assert v["total"] == 6 and v["elements"][0]["action_libelle"] == "Compte validé"
    j = client.get("/api/v1/admin/journal?du=2026-12-01&au=2026-12-01").json()
    assert j["total"] == 60
    assert client.get("/api/v1/admin/journal?au=2026-11-30").json()["total"] == 0
    a = client.get("/api/v1/admin/journal?acteur=ANA").json()
    assert a["total"] == 55 and a["elements"][0]["acteur_libelle"] == "Ana Test (ana@ong.org)"
    b = client.get("/api/v1/admin/journal?acteur=bob@").json()
    assert b["total"] == 5
    assert client.get("/api/v1/admin/journal?acteur=%25").json()["total"] == 0


def test_libelles_acteur_supprime_et_systeme(client, bd):
    _admin(client, bd)
    bd.add_all([EntreeJournal(action="preparation_lancee", acteur_id=None),
                EntreeJournal(action="compte_supprime", acteur_id=9999, cible="compte:9999")])
    bd.commit()
    par_action = {e["action"]: e for e in client.get("/api/v1/admin/journal").json()["elements"]}
    assert par_action["preparation_lancee"]["acteur_libelle"] == "système"
    assert par_action["compte_supprime"]["acteur_libelle"] == "compte supprimé n° 9999"


def test_journal_refuse_les_filtres_invalides(client, bd):
    _admin(client, bd)
    assert client.get("/api/v1/admin/journal?action=inconnue").status_code == 422
    assert client.get("/api/v1/admin/journal?du=12-01-2026").status_code == 422
    assert client.get("/api/v1/admin/journal?page=0").status_code == 422


def test_routes_admin_reservees(client, bd):
    # Le schéma OpenAPI recense toutes les routes, y compris celles des routeurs inclus (tâches suivantes).
    routes = [
        (m.upper(), chemin_) for chemin_, ops in client.app.openapi()["paths"].items()
        if chemin_.startswith("/api/v1/admin") for m in ops
        if m.upper() in ("GET", "POST", "PUT", "PATCH", "DELETE")
    ]
    assert ("GET", "/api/v1/admin/journal") in routes

    def chemin(p):
        import re
        return re.sub(r"\{[^}]+\}", "1", p)

    def appeler(m, p):
        return client.request(m, chemin(p), json={} if m in ("POST", "PUT", "PATCH", "DELETE") else None)

    for m, p in routes:
        assert appeler(m, p).status_code == 401, (m, p)
    creer_compte_actif(bd, "simple@ong.org")
    assert connecter(client, "simple@ong.org").status_code == 200
    for m, p in routes:
        assert appeler(m, p).status_code == 403, (m, p)
