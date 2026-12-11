"""Tests de la demande d'accès et de la réinitialisation du mot de passe."""
import re
from datetime import datetime, timedelta, timezone

from conftest import connecter, courriels_recus, creer_compte_actif, vider_mailpit
from sahelapi.modeles import Compte, JetonReinitialisation, SessionCompte, Tentative
from sahelapi.securite import empreinte

MESSAGE_DEMANDE = "Votre demande a été enregistrée. Vous recevrez un courriel après son examen."
CORPS = {
    "nom": "Ana", "organisation": "ONG", "fonction": "Analyste", "motif": "Programmation",
    "courriel": "ana@ong.org",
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
    # aucun mot de passe utilisable : le demandeur n'en choisit pas
    for mdp in ("un-mot-de-passe-long", "", c.hash_mdp):
        assert connecter(client, "ana@ong.org", mdp).status_code in (401, 403)


def test_demande_ignore_un_mot_de_passe_fourni(client, bd):
    r = client.post(DEMANDE, json={**CORPS, "mot_de_passe": "un-mot-de-passe-long"})
    assert r.status_code == 202
    assert connecter(client, "ana@ong.org", "un-mot-de-passe-long").status_code in (401, 403)


def test_flux_complet_demande_validation_lien_connexion(client, bd):
    from taches import comptes

    client.post(DEMANDE, json=CORPS)
    vider_mailpit()
    comptes.valider(bd, "ana@ong.org")
    messages = courriels_recus("ana@ong.org")
    assert len(messages) == 1 and messages[0]["Subject"] == "Votre accès à SahelPredict est ouvert"
    assert "72 heures" in messages[0]["Text"]
    jeton = _jeton_du_courriel(messages[0])
    j = bd.query(JetonReinitialisation).one()
    assert j.empreinte == empreinte(jeton)
    assert timedelta(hours=71, minutes=59) < j.expire_le - datetime.now(timezone.utc) <= timedelta(hours=72)
    assert client.post(REINIT, json={"jeton": jeton, "mot_de_passe": "choisi-par-lui-12"}).status_code == 204
    assert connecter(client, "ana@ong.org", "choisi-par-lui-12").status_code == 200


def test_pas_de_connexion_sans_validation_meme_avec_lien(client, bd):
    """Un jeton n'ouvre rien tant que le compte n'est pas actif."""
    client.post(DEMANDE, json=CORPS)
    c = bd.query(Compte).one()
    bd.add(JetonReinitialisation(
        compte_id=c.id, empreinte=empreinte("force"),
        expire_le=datetime.now(timezone.utc) + timedelta(hours=1),
    ))
    bd.commit()
    r = client.post(REINIT, json={"jeton": "force", "mot_de_passe": "choisi-par-lui-12"})
    assert r.status_code == 400
    assert connecter(client, "ana@ong.org", "choisi-par-lui-12").status_code in (401, 403)


def test_courriel_normalise_et_doublon(client, bd):
    corps = {**CORPS, "courriel": "  Ana@ONG.org "}
    r1 = client.post(DEMANDE, json=corps)
    r2 = client.post(DEMANDE, json={**corps, "courriel": "ana@ong.org", "nom": "Autre"})
    assert r1.status_code == r2.status_code == 202 and r1.json() == r2.json()
    assert bd.query(Compte).filter_by(courriel="ana@ong.org").count() == 1
    # la demande en double n'écrase rien
    c = bd.query(Compte).one()
    assert c.nom == "Ana"


def test_demande_sur_compte_actif_ne_change_rien(client, bd):
    creer_compte_actif(bd, "ana@ong.org")
    r = client.post(DEMANDE, json=CORPS)
    assert r.status_code == 202 and r.json() == {"message": MESSAGE_DEMANDE}
    c = bd.query(Compte).one()
    assert c.statut == "actif" and c.nom == "Ana Test"


def test_demande_validation_422(client, bd):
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
    assert "dans l'heure qui suit\u00a0:" in messages[0]["Text"]
    assert "ignorez ce message\u00a0: votre mot de passe" in messages[0]["Text"]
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
    assert "/reinitialiser?jeton=" in oui[0]["Text"]
    assert "/reinitialiser" not in non[0]["Text"]
    assert len(non) == 1 and "SahelPredict" in non[0]["Subject"]


def test_validation_survit_a_une_panne_smtp(bd, monkeypatch):
    from sahelapi import courriel
    from taches import comptes

    monkeypatch.setattr(courriel, "envoyer", lambda *a, **k: (_ for _ in ()).throw(OSError("panne")))
    creer_compte_actif(bd, "oui@ong.org", statut="en_attente")
    assert comptes.valider(bd, "oui@ong.org").statut == "actif"


def test_reinitialiser_supprime_les_autres_jetons(client, bd):
    compte = creer_compte_actif(bd, "ana@ong.org")
    for nom in ("a", "b"):
        bd.add(JetonReinitialisation(
            compte_id=compte.id, empreinte=empreinte(nom),
            expire_le=datetime.now(timezone.utc) + timedelta(hours=1),
        ))
    bd.commit()
    assert client.post(REINIT, json={"jeton": "a", "mot_de_passe": "nouveau-mot-de-passe-9"}).status_code == 204
    assert client.post(REINIT, json={"jeton": "b", "mot_de_passe": "autre-mot-de-passe-99"}).status_code == 400


def test_desactiver_supprime_les_jetons(bd):
    from taches import comptes

    compte = creer_compte_actif(bd, "ana@ong.org")
    bd.add(JetonReinitialisation(
        compte_id=compte.id, empreinte=empreinte("a"),
        expire_le=datetime.now(timezone.utc) + timedelta(hours=1),
    ))
    bd.commit()
    comptes.desactiver(bd, "ana@ong.org")
    assert bd.query(JetonReinitialisation).count() == 0
