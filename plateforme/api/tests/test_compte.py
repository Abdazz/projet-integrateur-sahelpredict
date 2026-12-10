"""Tests de la page « Mon compte » : profil, thème, mot de passe, demande de suppression."""
from conftest import connecter, creer_compte_actif
from sahelapi.modeles import Compte, SessionCompte

MOT = "mot-de-passe-solide-1"
NOUVEAU = "nouveau-mot-de-passe-9"


def test_patch_theme(client, bd):
    creer_compte_actif(bd, "ana@ong.org")
    connecter(client, "ana@ong.org")
    r = client.patch("/api/v1/moi", json={"theme": "sombre"})
    assert r.status_code == 200 and r.json()["theme"] == "sombre"
    assert client.get("/api/v1/moi").json()["theme"] == "sombre"
    assert client.patch("/api/v1/moi", json={"theme": "fluo"}).status_code == 422


def test_patch_profil_partiel(client, bd):
    creer_compte_actif(bd, "ana@ong.org")
    connecter(client, "ana@ong.org")
    r = client.patch("/api/v1/moi", json={"nom": "  Ana B. ", "fonction": "Cheffe"})
    assert r.status_code == 200
    assert (r.json()["nom"], r.json()["fonction"], r.json()["organisation"]) == ("Ana B.", "Cheffe", "ONG Test")
    assert client.patch("/api/v1/moi", json={"nom": ""}).status_code == 422
    # le courriel, le rôle et le statut ne sont pas modifiables par cette route
    r = client.patch("/api/v1/moi", json={"role": "administrateur", "courriel": "x@y.org"})
    assert r.status_code == 200 and r.json()["role"] == "utilisateur" and r.json()["courriel"] == "ana@ong.org"


def test_patch_sans_session(client):
    assert client.patch("/api/v1/moi", json={"theme": "clair"}).status_code == 401


def test_changement_mot_de_passe_ferme_autres_sessions(client, bd):
    from fastapi.testclient import TestClient
    from sahelapi.app import creer_app

    creer_compte_actif(bd, "ana@ong.org")
    connecter(client, "ana@ong.org")
    with TestClient(creer_app(), headers={"Origin": "http://localhost:3000"}) as autre:
        assert connecter(autre, "ana@ong.org").status_code == 200
        assert bd.query(SessionCompte).count() == 2
        r = client.post("/api/v1/moi/mot-de-passe", json={"actuel": MOT, "nouveau": NOUVEAU})
        assert r.status_code == 204
        assert client.get("/api/v1/moi").status_code == 200  # la session courante est conservée
        assert autre.get("/api/v1/moi").status_code == 401  # l'autre est fermée
    bd.expire_all()
    assert bd.query(SessionCompte).count() == 1
    with TestClient(creer_app(), headers={"Origin": "http://localhost:3000"}) as neuf:
        assert connecter(neuf, "ana@ong.org", MOT).status_code == 401
        assert connecter(neuf, "ana@ong.org", NOUVEAU).status_code == 200


def test_changement_mot_de_passe_refus(client, bd):
    creer_compte_actif(bd, "ana@ong.org")
    connecter(client, "ana@ong.org")
    r = client.post("/api/v1/moi/mot-de-passe", json={"actuel": "faux-faux-faux-1", "nouveau": NOUVEAU})
    assert r.status_code == 400
    assert client.post("/api/v1/moi/mot-de-passe", json={"actuel": MOT, "nouveau": "court"}).status_code == 422
    assert connecter(client, "ana@ong.org", MOT).status_code == 200  # inchangé


def test_limitation_changement_mot_de_passe(client, bd, ip_client):
    creer_compte_actif(bd, "ana@ong.org")
    connecter(client, "ana@ong.org")
    for _ in range(5):
        r = client.post("/api/v1/moi/mot-de-passe", json={"actuel": "faux-faux-faux-1", "nouveau": NOUVEAU})
        assert r.status_code == 400
    r = client.post("/api/v1/moi/mot-de-passe", json={"actuel": MOT, "nouveau": NOUVEAU})
    assert r.status_code == 429


def test_changement_mot_de_passe_reussi_pas_compte_comme_echec(client, bd, ip_client):
    creer_compte_actif(bd, "ana@ong.org")
    connecter(client, "ana@ong.org")
    mdp = MOT
    for i in range(6):
        nouveau = f"nouveau-mot-de-passe-{i}"
        assert client.post("/api/v1/moi/mot-de-passe", json={"actuel": mdp, "nouveau": nouveau}).status_code == 204
        mdp = nouveau


def test_changement_mot_de_passe_invalide_les_liens_en_attente(client, bd):
    from datetime import datetime, timedelta, timezone

    from sahelapi.modeles import JetonReinitialisation
    from sahelapi.securite import empreinte

    compte = creer_compte_actif(bd, "ana@ong.org")
    bd.add(JetonReinitialisation(
        compte_id=compte.id, empreinte=empreinte("lien"),
        expire_le=datetime.now(timezone.utc) + timedelta(hours=1),
    ))
    bd.commit()
    connecter(client, "ana@ong.org")
    assert client.post("/api/v1/moi/mot-de-passe", json={"actuel": MOT, "nouveau": NOUVEAU}).status_code == 204
    r = client.post("/api/v1/auth/reinitialiser", json={"jeton": "lien", "mot_de_passe": "pirate-mot-de-passe-1"})
    assert r.status_code == 400


def test_demande_suppression_garde_la_premiere_date(client, bd):
    creer_compte_actif(bd, "ana@ong.org")
    connecter(client, "ana@ong.org")
    client.post("/api/v1/moi/demande-suppression")
    premiere = bd.query(Compte).one().suppression_demandee_le
    bd.expire_all()
    assert client.post("/api/v1/moi/demande-suppression").status_code == 204
    bd.expire_all()
    assert bd.query(Compte).one().suppression_demandee_le == premiere


def test_demande_suppression(client, bd):
    creer_compte_actif(bd, "ana@ong.org")
    assert client.post("/api/v1/moi/demande-suppression").status_code == 401
    connecter(client, "ana@ong.org")
    assert client.post("/api/v1/moi/demande-suppression").status_code == 204
    c = bd.query(Compte).one()
    assert c.suppression_demandee_le is not None and c.statut == "actif"
