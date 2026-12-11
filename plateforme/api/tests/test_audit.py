"""Journal d'audit : enregistrement, refus des secrets, consultation filtrée, purge, routes réservées."""
import json
from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import select

from sahelapi import audit, securite
from sahelapi.modeles import ACTIONS_JOURNAL, Compte, EntreeJournal, Tentative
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
    assert audit.ACTIONS is ACTIONS_JOURNAL and len(audit.ACTIONS) == 16  # 14 du lot 2, 2 de la migration 0008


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
    compte = creer_compte_actif(bd, "ana@ong.org")
    connecter(client, "ana@ong.org")
    assert client.post("/api/v1/auth/deconnexion-partout").status_code == 204
    (e,) = entrees(bd, "deconnexion_partout")
    assert e.acteur_id == compte.id

    jeton = securite.creer_jeton_reinitialisation(bd, compte.id, timedelta(hours=1))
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


def _refuse(bd, courriel, refuse_il_y_a=None, cree_il_y_a=None, maintenant=None):
    """Compte refusé ; ``refuse_le`` (ou, à défaut, ``cree_le``) reculé du nombre de jours indiqué."""
    maintenant = maintenant or datetime.now(UTC)
    compte = creer_compte_actif(bd, courriel, statut="refuse")
    compte.refuse_le = None if refuse_il_y_a is None else maintenant - timedelta(days=refuse_il_y_a)
    if cree_il_y_a is not None:
        compte.cree_le = maintenant - timedelta(days=cree_il_y_a)
    bd.commit()
    return compte


def test_purge_des_demandes_refusees_depuis_plus_de_30_jours(bd):
    maintenant = datetime.now(UTC)
    ancien = _refuse(bd, "ancien@ong.org", refuse_il_y_a=31, cree_il_y_a=40)
    recent = _refuse(bd, "recent@ong.org", refuse_il_y_a=29, cree_il_y_a=40)
    sans_date = _refuse(bd, "sansdate@ong.org", cree_il_y_a=31)  # refuse_le nul : cree_le fait foi
    sans_date_recent = _refuse(bd, "sansdate2@ong.org", cree_il_y_a=10)
    actif = creer_compte_actif(bd, "actif@ong.org")
    actif.cree_le = maintenant - timedelta(days=400)
    ids = {"ancien": ancien.id, "sans_date": sans_date.id}
    bd.add_all([
        Tentative(type="demande_acces", ip="10.0.0.1", courriel="ancien@ong.org", le=maintenant - timedelta(days=35)),
        Tentative(type="demande_acces", ip="10.0.0.2", courriel="recent@ong.org", le=maintenant - timedelta(days=35)),
        EntreeJournal(action="demande_acces", cible=f"compte:{ancien.id}", details={"courriel": "ancien@ong.org"},
                      le=maintenant - timedelta(days=35)),
    ])
    bd.commit()

    r = purger.purger(bd, maintenant)

    assert r["comptes_refuses"] == 2
    bd.expire_all()
    restants = {c.courriel for c in bd.query(Compte)}
    assert restants == {"recent@ong.org", "sansdate2@ong.org", "actif@ong.org"}
    assert [t.courriel for t in bd.query(Tentative)] == ["recent@ong.org"]
    (demande,) = entrees(bd, "demande_acces")
    assert "courriel" not in demande.details
    supprimes = entrees(bd, "compte_supprime")
    assert sorted(e.cible for e in supprimes) == sorted(f"compte:{i}" for i in ids.values())
    assert all(e.acteur_id is None and e.details == {"origine": "purge"} for e in supprimes)
    assert recent.id and sans_date_recent.id


def test_purge_sans_demande_refusee_ancienne(bd):
    assert purger.purger(bd)["comptes_refuses"] == 0


def test_purge_ne_supprime_pas_les_comptes_dont_la_suppression_est_demandee(bd):
    compte = creer_compte_actif(bd, "partir@ong.org")
    compte.suppression_demandee_le = datetime.now(UTC) - timedelta(days=90)
    bd.commit()
    purger.purger(bd)
    bd.expire_all()
    assert bd.query(Compte).filter_by(courriel="partir@ong.org").count() == 1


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


def _routes_reelles(routes):
    """Énumère récursivement les routes effectives (descend dans les routeurs inclus)."""
    for r in routes:
        if hasattr(r, "effective_candidates"):
            yield from _routes_reelles(r.effective_candidates())
        else:
            yield r


def test_routes_admin_reservees(client, bd):
    import re

    reelles = {
        (m, r.path) for r in _routes_reelles(client.app.routes) if r.path.startswith("/api/v1/admin")
        for m in r.methods if m in ("GET", "POST", "PUT", "PATCH", "DELETE")
    }
    schema = {
        (m.upper(), p) for p, ops in client.app.openapi()["paths"].items()
        if p.startswith("/api/v1/admin") for m in ops if m.upper() in ("GET", "POST", "PUT", "PATCH", "DELETE")
    }
    # Une route masquée du schéma (include_in_schema=False) ferait échouer cette égalité.
    assert reelles == schema
    # Plancher seulement : les tâches suivantes ajoutent des routes admin ; ne pas figer la liste ici,
    # ce test doit rester générique pour les couvrir automatiquement.
    assert len(reelles) >= 1
    routes = sorted(reelles)

    def appeler(m, p):
        corps = {} if m in ("POST", "PUT", "PATCH", "DELETE") else None
        return client.request(m, re.sub(r"\{[^}]+\}", "1", p), json=corps)

    for m, p in routes:
        assert appeler(m, p).status_code == 401, (m, p)
    creer_compte_actif(bd, "simple@ong.org")
    assert connecter(client, "simple@ong.org").status_code == 200
    for m, p in routes:
        assert appeler(m, p).status_code == 403, (m, p)


def test_courriel_invalide_jamais_journalise(client, bd):
    """Un mot de passe saisi dans le champ courriel n'est conservé nulle part dans le journal."""
    for saisie in ("Mot-de-passe-solide-123", "mon mot de passe@ici", "a@b@c.org"):
        client.post("/api/v1/auth/connexion", json={"courriel": saisie, "mot_de_passe": "x" * 12})
    es = entrees(bd, "connexion_echouee")
    assert [e.details for e in es] == [{"courriel": "(invalide)", "motif": "identifiants"}] * 3
    tout = json.dumps([[e.details, e.cible, e.ip] for e in bd.query(EntreeJournal)])
    assert "Mot-de-passe-solide-123" not in tout and "mon mot de passe" not in tout


def test_journal_bornes_de_jours_et_dates(client, bd):
    _admin(client, bd)
    bd.query(EntreeJournal).delete()
    for h, cible in [((1, 0, 0, 0), "debut"), ((1, 23, 59, 59), "fin"), ((2, 0, 0, 0), "suivant"),
                     ((30, 23, 59, 59), "veille")]:
        bd.add(EntreeJournal(action="compte_valide", cible=cible,
                             le=datetime(2026, 11 if h[0] == 30 else 12, h[0], *h[1:], tzinfo=UTC)))
    bd.commit()
    jour = client.get("/api/v1/admin/journal?du=2026-12-01&au=2026-12-01").json()
    assert sorted(e["cible"] for e in jour["elements"]) == ["debut", "fin"]
    inverse = client.get("/api/v1/admin/journal?du=2026-12-02&au=2026-12-01")
    assert inverse.status_code == 200 and inverse.json()["total"] == 0 and inverse.json()["elements"] == []
    assert client.get("/api/v1/admin/journal?au=01-12-2026").status_code == 422
