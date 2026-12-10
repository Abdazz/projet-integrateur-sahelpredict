"""Tests de la demande d'accès et de la réinitialisation du mot de passe."""
import re
from datetime import datetime, timedelta, timezone

from conftest import connecter, courriels_recus, creer_compte_actif, vider_mailpit
from sahelapi.modeles import Compte, JetonReinitialisation, SessionCompte, Tentative
from sahelapi.securite import empreinte, verifier

MESSAGE_DEMANDE = "Votre demande a été enregistrée. Vous recevrez un courriel après son examen."
CORPS = {
    "nom": "Ana", "organisation": "ONG", "fonction": "Analyste", "motif": "Programmation",
    "courriel": "ana@ong.org", "mot_de_passe": "un-mot-de-passe-long",
}
DEMANDE = "/api/v1/auth/demande-acces"
OUBLI = "/api/v1/auth/mot-de-passe-oublie"
REINIT = "/api/v1/auth/reinitialiser"


def _jeton_du_courriel(message: dict) -> str:
    trouve = re.search(r"http://localhost:3000/reinitialiser\?jeton=([A-Za-z0-9_-]+)", message["Text"])
    assert trouve, message["Text"]
    return trouve.group(1)


def test_demande_cree_compte_en_attente(client, bd):
    r = client.post(DEMANDE, json=CORPS)
    assert r.status_code == 202 and r.json() == {"message": MESSAGE_DEMANDE}
    c = bd.query(Compte).filter_by(courriel="ana@ong.org").one()
    assert (c.statut, c.role, c.motif) == ("en_attente", "utilisateur", "Programmation")
    assert c.hash_mdp != CORPS["mot_de_passe"] and verifier(c.hash_mdp, CORPS["mot_de_passe"])
    # un compte en attente ne peut pas se connecter
    assert connecter(client, "ana@ong.org", CORPS["mot_de_passe"]).status_code == 403


def test_courriel_normalise_et_doublon(client, bd):
    corps = {**CORPS, "courriel": "  Ana@ONG.org "}
    r1 = client.post(DEMANDE, json=corps)
    r2 = client.post(DEMANDE, json={**corps, "courriel": "ana@ong.org", "mot_de_passe": "autre-mot-de-passe-1"})
    assert r1.status_code == r2.status_code == 202 and r1.json() == r2.json()
    assert bd.query(Compte).filter_by(courriel="ana@ong.org").count() == 1
    # la demande en double n'écrase rien : le mot de passe d'origine reste valide
    c = bd.query(Compte).one()
    assert verifier(c.hash_mdp, CORPS["mot_de_passe"])


def test_demande_sur_compte_actif_ne_change_rien(client, bd):
    creer_compte_actif(bd, "ana@ong.org")
    r = client.post(DEMANDE, json=CORPS)
    assert r.status_code == 202 and r.json() == {"message": MESSAGE_DEMANDE}
    c = bd.query(Compte).one()
    assert c.statut == "actif" and c.nom == "Ana Test"


def test_demande_validation_422(client, bd):
    assert client.post(DEMANDE, json={**CORPS, "mot_de_passe": "court"}).status_code == 422
    assert client.post(DEMANDE, json={**CORPS, "mot_de_passe": "x" * 11}).status_code == 422
    for champ in ("nom", "organisation", "fonction", "motif", "courriel"):
        assert client.post(DEMANDE, json={**CORPS, champ: ""}).status_code == 422, champ
        assert client.post(DEMANDE, json={**CORPS, champ: "   "}).status_code == 422, champ
    assert client.post(DEMANDE, json={**CORPS, "courriel": "sans-arobase"}).status_code == 422
    assert bd.query(Compte).count() == 0


def test_limitation_demande_acces_par_ip(client, bd, ip_client):
    for i in range(5):
        assert client.post(DEMANDE, json={**CORPS, "courriel": f"u{i}@ong.org"}).status_code == 202
    r = client.post(DEMANDE, json={**CORPS, "courriel": "u6@ong.org"})
    assert r.status_code == 429
    assert bd.query(Compte).count() == 5
    ip_client["ip"] = "10.0.0.2"  # une autre adresse n'est pas touchée
    assert client.post(DEMANDE, json={**CORPS, "courriel": "u7@ong.org"}).status_code == 202
    assert bd.query(Tentative).filter_by(type="demande_acces").count() == 6


def test_limitation_mot_de_passe_oublie_par_ip(client, bd, ip_client):
    for _ in range(5):
        assert client.post(OUBLI, json={"courriel": "inconnu@ong.org"}).status_code == 202
    assert client.post(OUBLI, json={"courriel": "inconnu@ong.org"}).status_code == 429
    ip_client["ip"] = "10.0.0.2"
    assert client.post(OUBLI, json={"courriel": "inconnu@ong.org"}).status_code == 202


def test_oubli_meme_reponse_compte_connu_ou_inconnu(client, bd):
    creer_compte_actif(bd, "ana@ong.org")
    r1 = client.post(OUBLI, json={"courriel": "ana@ong.org"})
    r2 = client.post(OUBLI, json={"courriel": "personne@ong.org"})
    assert r1.status_code == r2.status_code == 202 and r1.json() == r2.json()
    assert "message" in r1.json()
    assert bd.query(JetonReinitialisation).count() == 1


def test_oubli_compte_non_actif_aucun_jeton(client, bd):
    creer_compte_actif(bd, "att@ong.org", statut="en_attente")
    creer_compte_actif(bd, "des@ong.org", statut="desactive")
    for c in ("att@ong.org", "des@ong.org"):
        assert client.post(OUBLI, json={"courriel": c}).status_code == 202
    assert bd.query(JetonReinitialisation).count() == 0


def test_oubli_echec_smtp_meme_reponse(client, bd, monkeypatch):
    from sahelapi import courriel

    def panne(*a, **k):
        raise OSError("SMTP indisponible")

    monkeypatch.setattr(courriel, "envoyer", panne)
    creer_compte_actif(bd, "ana@ong.org")
    r1 = client.post(OUBLI, json={"courriel": "ana@ong.org"})
    r2 = client.post(OUBLI, json={"courriel": "personne@ong.org"})
    assert r1.status_code == r2.status_code == 202 and r1.json() == r2.json()


def test_reinitialisation_complete(client, bd):
    creer_compte_actif(bd, "ana@ong.org")
    # une session ouverte avant la réinitialisation doit disparaître
    assert connecter(client, "ana@ong.org").status_code == 200
    assert bd.query(SessionCompte).count() == 1
    vider_mailpit()
    assert client.post(OUBLI, json={"courriel": " ANA@ong.org"}).status_code == 202
    messages = courriels_recus("ana@ong.org")
    assert len(messages) == 1
    jeton = _jeton_du_courriel(messages[0])
    # seule l'empreinte est stockée, valable environ une heure
    j = bd.query(JetonReinitialisation).one()
    assert j.empreinte == empreinte(jeton) and jeton not in j.empreinte
    assert timedelta(minutes=59) < j.expire_le - datetime.now(timezone.utc) <= timedelta(hours=1)

    r = client.post(REINIT, json={"jeton": jeton, "mot_de_passe": "nouveau-mot-de-passe-9"})
    assert r.status_code == 204
    bd.expire_all()
    assert bd.query(SessionCompte).count() == 0  # toutes les sessions sont supprimées
    assert client.get("/api/v1/moi").status_code == 401
    assert connecter(client, "ana@ong.org").status_code == 401  # ancien mot de passe
    assert connecter(client, "ana@ong.org", "nouveau-mot-de-passe-9").status_code == 200
    # le jeton réutilisé est refusé
    r = client.post(REINIT, json={"jeton": jeton, "mot_de_passe": "encore-un-autre-mdp-1"})
    assert r.status_code == 400 and r.json()["detail"] == "Lien invalide ou expiré."


def test_jeton_invalide_ou_expire(client, bd):
    compte = creer_compte_actif(bd, "ana@ong.org")
    r = client.post(REINIT, json={"jeton": "n-importe-quoi", "mot_de_passe": "nouveau-mot-de-passe-9"})
    assert r.status_code == 400 and r.json()["detail"] == "Lien invalide ou expiré."
    bd.add(JetonReinitialisation(
        compte_id=compte.id, empreinte=empreinte("expire"),
        expire_le=datetime.now(timezone.utc) - timedelta(seconds=1),
    ))
    bd.commit()
    r = client.post(REINIT, json={"jeton": "expire", "mot_de_passe": "nouveau-mot-de-passe-9"})
    assert r.status_code == 400
    assert connecter(client, "ana@ong.org").status_code == 200  # mot de passe inchangé


def test_reinitialisation_mot_de_passe_trop_court(client, bd):
    compte = creer_compte_actif(bd, "ana@ong.org")
    bd.add(JetonReinitialisation(
        compte_id=compte.id, empreinte=empreinte("valide"),
        expire_le=datetime.now(timezone.utc) + timedelta(hours=1),
    ))
    bd.commit()
    assert client.post(REINIT, json={"jeton": "valide", "mot_de_passe": "court"}).status_code == 422
    bd.expire_all()
    assert bd.query(JetonReinitialisation).one().utilise_le is None  # non consommé
    assert client.post(REINIT, json={"jeton": "valide", "mot_de_passe": "nouveau-mot-de-passe-9"}).status_code == 204


def test_nouvelle_demande_invalide_ancien_jeton(client, bd):
    creer_compte_actif(bd, "ana@ong.org")
    client.post(OUBLI, json={"courriel": "ana@ong.org"})
    client.post(OUBLI, json={"courriel": "ana@ong.org"})
    assert bd.query(JetonReinitialisation).filter(JetonReinitialisation.utilise_le.is_(None)).count() == 1


def test_validation_et_refus_envoient_un_courriel(bd):
    from taches import comptes

    creer_compte_actif(bd, "oui@ong.org", statut="en_attente")
    creer_compte_actif(bd, "non@ong.org", statut="en_attente")
    vider_mailpit()
    comptes.valider(bd, "oui@ong.org")
    comptes.refuser(bd, "non@ong.org")
    oui = courriels_recus("oui@ong.org")
    non = courriels_recus("non@ong.org")
    assert len(oui) == 1 and oui[0]["Subject"] == "Votre accès à SahelPredict est ouvert"
    assert len(non) == 1 and "SahelPredict" in non[0]["Subject"]


def test_validation_survit_a_une_panne_smtp(bd, monkeypatch):
    from sahelapi import courriel
    from taches import comptes

    monkeypatch.setattr(courriel, "envoyer", lambda *a, **k: (_ for _ in ()).throw(OSError("panne")))
    creer_compte_actif(bd, "oui@ong.org", statut="en_attente")
    assert comptes.valider(bd, "oui@ong.org").statut == "actif"
