"""Tests de la connexion, des sessions et des protections associées."""
from datetime import datetime, timedelta, timezone

from conftest import connecter, creer_compte_actif
from sahelapi.modeles import SessionCompte, Tentative
from sahelapi.securite import ouvrir_session

MOT = "mot-de-passe-solide-1"


def test_connexion_ok_pose_cookie_httponly(client, bd):
    creer_compte_actif(bd, "ana@ong.org")
    r = connecter(client, "  ANA@ONG.org ")
    assert r.status_code == 200
    assert r.json() == {
        "courriel": "ana@ong.org", "nom": "Ana Test", "organisation": "ONG Test",
        "fonction": "Analyste", "role": "utilisateur", "theme": "systeme",
        "notifications_publication": False,
    }
    cookie = r.headers["set-cookie"].lower()
    assert "sp_session=" in cookie and "httponly" in cookie
    assert "samesite=lax" in cookie and "path=/" in cookie
    assert "secure" not in cookie  # cookie_securise = false en test
    # seule l'empreinte est stockée
    jeton = client.cookies["sp_session"]
    assert bd.query(SessionCompte).filter_by(empreinte_jeton=jeton).count() == 0
    assert bd.query(SessionCompte).count() == 1
    assert client.get("/api/v1/moi").json()["courriel"] == "ana@ong.org"


def test_mauvais_mot_de_passe_message_generique(client, bd):
    creer_compte_actif(bd, "ana@ong.org")
    r1 = connecter(client, "ana@ong.org", "faux-mot-de-passe")
    r2 = connecter(client, "inconnu@ong.org", "faux-mot-de-passe")
    assert r1.status_code == r2.status_code == 401
    assert r1.json() == r2.json() == {"detail": "Courriel ou mot de passe incorrect."}


def test_compte_en_attente_refuse(client, bd):
    creer_compte_actif(bd, "a@ong.org", statut="en_attente")
    creer_compte_actif(bd, "b@ong.org", statut="refuse")
    creer_compte_actif(bd, "c@ong.org", statut="desactive")
    r = connecter(client, "a@ong.org")
    assert r.status_code == 403
    assert r.json()["detail"] == "Votre demande d'accès est en cours d'examen."
    for c in ("b@ong.org", "c@ong.org"):
        r = connecter(client, c)
        assert r.status_code == 403 and r.json()["detail"] == "Ce compte n'est pas actif."
    assert "sp_session" not in client.cookies
    # mot de passe faux sur un compte en attente : message générique
    assert connecter(client, "a@ong.org", "faux-mot-de-passe").status_code == 401


def test_moi_sans_session_401(client):
    r = client.get("/api/v1/moi")
    assert r.status_code == 401
    assert r.json()["detail"] == "Session absente ou expirée"


def test_session_expiree_refusee(client, bd):
    compte = creer_compte_actif(bd, "ana@ong.org")
    connecter(client, "ana@ong.org")
    assert client.get("/api/v1/moi").status_code == 200
    bd.query(SessionCompte).update({"expire_le": datetime.now(timezone.utc) - timedelta(seconds=1)})
    bd.commit()
    assert client.get("/api/v1/moi").status_code == 401


def test_deconnexion_efface_la_session(client, bd):
    creer_compte_actif(bd, "ana@ong.org")
    connecter(client, "ana@ong.org")
    r = client.post("/api/v1/auth/deconnexion")
    assert r.status_code == 204
    assert bd.query(SessionCompte).count() == 0
    assert client.get("/api/v1/moi").status_code == 401


def test_deconnexion_partout(client, bd):
    compte = creer_compte_actif(bd, "ana@ong.org")
    connecter(client, "ana@ong.org")
    autre = ouvrir_session(bd, compte)  # seconde session (autre appareil)
    assert bd.query(SessionCompte).count() == 2
    assert client.post("/api/v1/auth/deconnexion-partout").status_code == 204
    assert bd.query(SessionCompte).count() == 0
    assert client.get("/api/v1/moi").status_code == 401
    client.cookies.set("sp_session", autre)
    assert client.get("/api/v1/moi").status_code == 401


def test_deconnexion_partout_exige_une_session(client):
    assert client.post("/api/v1/auth/deconnexion-partout").status_code == 401


def test_limitation(client, bd):
    creer_compte_actif(bd, "ana@ong.org")
    for _ in range(5):
        assert connecter(client, "ana@ong.org", "faux-mot-de-passe").status_code == 401
    r = connecter(client, "ana@ong.org", "faux-mot-de-passe")
    assert r.status_code == 429
    assert r.json()["detail"] == "Trop de tentatives, réessayez dans 15 minutes."
    # même avec le bon mot de passe, tant que la limite est atteinte
    assert connecter(client, "ANA@ong.org", MOT).status_code == 429


def test_limitation_courriel_inconnu_aussi(client):
    for _ in range(5):
        assert connecter(client, "x@ong.org", "faux-mot-de-passe").status_code == 401
    assert connecter(client, "x@ong.org", "faux-mot-de-passe").status_code == 429


def test_limitation_expire_apres_15_minutes(client, bd):
    creer_compte_actif(bd, "ana@ong.org")
    for _ in range(5):
        connecter(client, "ana@ong.org", "faux-mot-de-passe")
    bd.query(Tentative).update({"le": datetime.now(timezone.utc) - timedelta(minutes=16)})
    bd.commit()
    assert connecter(client, "ana@ong.org", MOT).status_code == 200


def test_limitation_par_ip(client, bd):
    for i in range(30):
        bd.add(Tentative(type="connexion", courriel=f"u{i}@ong.org", ip="testclient", reussie=False))
    bd.commit()
    assert connecter(client, "nouveau@ong.org", MOT).status_code == 429


def test_origine_refusee(client):
    r = client.post("/api/v1/auth/deconnexion", headers={"Origin": "https://exemple.org"})
    assert r.status_code == 403 and r.json()["detail"] == "Origine refusée"
    # origine absente : refusée aussi
    r = client.post("/api/v1/auth/connexion", json={"courriel": "a@b.c", "mot_de_passe": "x"},
                    headers={"Origin": ""})
    assert r.status_code == 403
    # les lectures ne sont pas soumises au contrôle
    assert client.get("/api/v1/sante", headers={"Origin": "https://exemple.org"}).status_code == 200


def test_limitation_par_couple_courriel_ip(client, bd, ip_client):
    creer_compte_actif(bd, "ana@ong.org")
    for _ in range(5):
        assert connecter(client, "ana@ong.org", "faux-mot-de-passe").status_code == 401
    assert connecter(client, "ana@ong.org", "faux-mot-de-passe").status_code == 429
    # depuis une seconde IP, la tentative est encore évaluée
    ip_client["ip"] = "10.0.0.2"
    assert connecter(client, "ana@ong.org", "faux-mot-de-passe").status_code == 401
    assert connecter(client, "ana@ong.org", MOT).status_code == 200


def test_limitation_par_courriel_toutes_ip(client, bd, ip_client):
    creer_compte_actif(bd, "ana@ong.org")
    for i in range(20):
        ip_client["ip"] = f"10.0.1.{i}"
        assert connecter(client, "ana@ong.org", "faux-mot-de-passe").status_code == 401
    ip_client["ip"] = "10.0.2.1"
    assert connecter(client, "ana@ong.org", MOT).status_code == 429


def test_tentative_enregistree_avant_la_verification(client, bd, monkeypatch):
    from sahelapi import securite

    creer_compte_actif(bd, "ana@ong.org")
    vu = {}

    def faux_verifier(hash_, mdp):
        with db_session() as autre:  # autre connexion : la ligne doit déjà être validée
            vu["n"] = autre.query(Tentative).filter_by(
                type="connexion", courriel="ana@ong.org", reussie=False).count()
        return False

    from sahelapi.db import SessionLocal as db_session
    monkeypatch.setattr(securite, "verifier", faux_verifier)
    assert connecter(client, "ana@ong.org", "x").status_code == 401
    assert vu["n"] == 1


def test_tentative_reussie_marquee_apres_succes(client, bd):
    creer_compte_actif(bd, "ana@ong.org")
    assert connecter(client, "ana@ong.org").status_code == 200
    lignes = bd.query(Tentative).all()
    assert [t.reussie for t in lignes] == [True]


def test_session_stockee_sous_forme_d_empreinte_sha256(client, bd):
    import hashlib

    creer_compte_actif(bd, "ana@ong.org")
    connecter(client, "ana@ong.org")
    jeton = client.cookies["sp_session"]
    attendu = hashlib.sha256(jeton.encode("utf-8")).hexdigest()
    assert [s.empreinte_jeton for s in bd.query(SessionCompte).all()] == [attendu]


def test_post_sans_en_tete_origin_refuse():
    from fastapi.testclient import TestClient
    from sahelapi.app import creer_app

    with TestClient(creer_app()) as nu:  # aucun en-tête Origin
        r = nu.post("/api/v1/auth/connexion", json={"courriel": "a@b.c", "mot_de_passe": "x"})
        assert r.status_code == 403 and r.json()["detail"] == "Origine refusée"
