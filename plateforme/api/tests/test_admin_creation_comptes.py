"""Création de comptes et nouveaux liens d'accès depuis l'administration web (11/12/2026).

``POST /api/v1/admin/comptes`` crée un compte actif sur invitation (même service que
``python -m taches.comptes inviter``) ; ``POST /api/v1/admin/comptes/{id}/lien`` crée un nouveau lien
d'accès pour un compte actif (comme ``taches.comptes lien``). Le lien n'est remis qu'une fois, dans la
réponse ; il n'est jamais journalisé ni réaffiché.
"""
import json
import re
from datetime import datetime, timedelta, timezone

import pytest

from conftest import connecter, courriels_recus, creer_compte_actif, vider_mailpit
from sahelapi.modeles import Compte, EntreeJournal, JetonReinitialisation
from sahelapi.securite import empreinte
from test_invitation import regler, sans_reseau  # noqa: F401 (fixtures partagées)

URL = "/api/v1/admin/comptes"
REINIT = "/api/v1/auth/reinitialiser"
CORPS = {"courriel": "xavier@ong.org", "nom": "Xavier Kaboré", "organisation": "ONG Sahel",
         "fonction": "Analyste", "role": "utilisateur"}
MOTIF_LIEN = re.compile(r"http://localhost:3000/reinitialiser\?jeton=([A-Za-z0-9_-]{40,})")


def _admin(client, bd, courriel="admin@sp.org"):
    compte = creer_compte_actif(bd, courriel, role="administrateur", nom="Adam Min")
    assert connecter(client, courriel).status_code == 200
    return compte


def _jeton(lien: str) -> str:
    trouve = MOTIF_LIEN.fullmatch(lien)
    assert trouve, lien
    return trouve.group(1)


def _journal(bd, action: str) -> list[EntreeJournal]:
    bd.expire_all()
    return bd.query(EntreeJournal).filter_by(action=action).order_by(EntreeJournal.id).all()


def _expire_dans_72_heures(iso: str) -> None:
    ecart = datetime.fromisoformat(iso) - datetime.now(timezone.utc)
    assert timedelta(hours=71, minutes=59) < ecart <= timedelta(hours=72)


# --- Droits ---

def test_non_connecte_401(client, bd, regler):
    regler()
    cible = creer_compte_actif(bd, "ana@ong.org")
    assert client.post(URL, json=CORPS).status_code == 401
    assert client.post(f"{URL}/{cible.id}/lien").status_code == 401
    assert bd.query(Compte).count() == 1 and bd.query(JetonReinitialisation).count() == 0


def test_analyste_403(client, bd, regler):
    regler()
    creer_compte_actif(bd, "analyste@ong.org")
    cible = creer_compte_actif(bd, "ana@ong.org")
    assert connecter(client, "analyste@ong.org").status_code == 200
    r = client.post(URL, json=CORPS)
    assert (r.status_code, r.json()) == (403, {"detail": "Accès réservé aux administrateurs"})
    assert client.post(f"{URL}/{cible.id}/lien").status_code == 403
    assert bd.query(Compte).filter_by(courriel="xavier@ong.org").count() == 0
    assert bd.query(JetonReinitialisation).count() == 0


def test_origine_etrangere_refusee(client, bd, regler):
    regler()
    _admin(client, bd)
    r = client.post(URL, json=CORPS, headers={"Origin": "https://exemple.org"})
    assert (r.status_code, r.json()) == (403, {"detail": "Origine refusée"})
    assert bd.query(Compte).filter_by(courriel="xavier@ong.org").count() == 0


# --- Création ---

def test_creer_un_compte(client, bd, regler):
    regler()
    admin = _admin(client, bd)
    vider_mailpit()
    r = client.post(URL, json={**CORPS, "courriel": " Xavier@ONG.org "})
    assert r.status_code == 201
    assert r.headers["cache-control"] == "no-store"
    corps = r.json()
    assert set(corps) == {"compte", "lien", "lien_expire_le", "courriel_envoye"}
    c = corps["compte"]
    assert (c["courriel"], c["nom"], c["organisation"], c["fonction"]) == (
        "xavier@ong.org", "Xavier Kaboré", "ONG Sahel", "Analyste")
    assert (c["statut"], c["statut_libelle"], c["role"], c["role_libelle"]) == (
        "actif", "Actif", "utilisateur", "Utilisateur")
    assert c["valide_le"] and "hash_mdp" not in c
    jeton = _jeton(corps["lien"])
    _expire_dans_72_heures(corps["lien_expire_le"])
    assert corps["courriel_envoye"] is True
    # Le même lien part par courriel (courriels actifs : Mailpit).
    (message,) = courriels_recus("xavier@ong.org")
    assert message["Subject"] == "Votre accès à SahelPredict est ouvert"
    assert corps["lien"] in message["Text"]
    # Base : un compte actif, un seul jeton (haché), dont l'empreinte correspond au lien.
    compte = bd.query(Compte).filter_by(courriel="xavier@ong.org").one()
    assert compte.id == c["id"] and compte.statut == "actif"
    (j,) = bd.query(JetonReinitialisation).filter_by(compte_id=compte.id).all()
    assert j.empreinte == empreinte(jeton)
    # Journal : acteur = l'administrateur connecté, origine web (pas « ligne de commande »), jamais le jeton.
    (e,) = _journal(bd, "compte_invite")
    assert e.acteur_id == admin.id and e.cible == f"compte:{compte.id}"
    assert e.details == {"role": "utilisateur"}
    assert e.ip
    for entree in _journal(bd, "compte_invite"):
        assert jeton not in json.dumps(entree.details) and jeton not in (entree.cible or "")
    # Le lien n'est jamais réaffiché : la liste des comptes ne le contient pas.
    assert jeton not in client.get(URL).text


def test_creer_un_administrateur(client, bd, regler):
    regler()
    _admin(client, bd)
    r = client.post(URL, json={**CORPS, "role": "administrateur"})
    assert r.status_code == 201
    assert (r.json()["compte"]["role"], r.json()["compte"]["role_libelle"]) == ("administrateur", "Administrateur")
    assert bd.query(Compte).filter_by(courriel="xavier@ong.org").one().role == "administrateur"
    (e,) = _journal(bd, "compte_invite")
    assert e.details == {"role": "administrateur"}


def test_creer_sans_courriels(client, bd, regler, sans_reseau):
    regler(smtp_hote="")
    _admin(client, bd)
    r = client.post(URL, json=CORPS)
    assert r.status_code == 201 and r.json()["courriel_envoye"] is False
    _jeton(r.json()["lien"])


def test_lien_utilisable_une_seule_fois(client, bd, regler):
    regler(smtp_hote="")
    _admin(client, bd)
    jeton = _jeton(client.post(URL, json=CORPS).json()["lien"])
    visiteur = client.__class__(client.app, headers={"Origin": "http://localhost:3000"})
    # Aucun mot de passe utilisable avant le choix par le lien.
    assert connecter(visiteur, "xavier@ong.org", "un-mot-de-passe-long").status_code == 401
    assert visiteur.post(REINIT, json={"jeton": jeton, "mot_de_passe": "choisi-par-xavier"}).status_code == 204
    assert connecter(visiteur, "xavier@ong.org", "choisi-par-xavier").status_code == 200
    assert visiteur.post(REINIT, json={"jeton": jeton, "mot_de_passe": "autre-mot-de-passe"}).status_code == 400


def test_doublon_insensible_a_la_casse(client, bd, regler):
    regler()
    _admin(client, bd)
    creer_compte_actif(bd, "xavier@ong.org", statut="en_attente")
    r = client.post(URL, json={**CORPS, "courriel": "XAVIER@Ong.org"})
    assert (r.status_code, r.json()) == (409, {"detail": "Un compte existe déjà pour xavier@ong.org."})
    assert bd.query(Compte).filter_by(courriel="xavier@ong.org").count() == 1
    assert bd.query(JetonReinitialisation).count() == 0
    assert _journal(bd, "compte_invite") == []


@pytest.mark.parametrize("changement", [
    {"courriel": "pas-un-courriel"},
    {"courriel": "x@y"},
    {"courriel": "a b@ong.org"},
    {"courriel": "x" * 250 + "@ong.org"},
    {"nom": ""},
    {"nom": "   "},
    {"organisation": "o" * 201},
    {"fonction": ""},
    {"role": "roi"},
    {"role": None},
])
def test_validation_422(client, bd, regler, changement):
    regler()
    _admin(client, bd)
    corps = {**CORPS, **changement}
    assert client.post(URL, json=corps).status_code == 422
    assert bd.query(Compte).count() == 1 and _journal(bd, "compte_invite") == []


@pytest.mark.parametrize("absent", ["courriel", "nom", "organisation", "fonction", "role"])
def test_champ_absent_422(client, bd, regler, absent):
    regler()
    _admin(client, bd)
    corps = {k: v for k, v in CORPS.items() if k != absent}
    assert client.post(URL, json=corps).status_code == 422


@pytest.mark.parametrize("changement, message", [
    ({"courriel": "pas-un-courriel"}, "Courriel invalide."),
    ({"courriel": "x" * 250 + "@ong.org"}, "Le courriel ne doit pas dépasser 254 caractères."),
    ({"nom": "  "}, "Renseignez le nom."),
    ({"organisation": ""}, "Renseignez l'organisation."),
    ({"fonction": "f" * 201}, "La fonction ne doit pas dépasser 200 caractères."),
])
def test_messages_de_validation_en_francais(client, bd, regler, changement, message):
    regler()
    _admin(client, bd)
    r = client.post(URL, json={**CORPS, **changement})
    assert r.status_code == 422 and r.json()["detail"][0]["msg"] == message


def test_champs_nettoyes(client, bd, regler):
    regler(smtp_hote="")
    _admin(client, bd)
    r = client.post(URL, json={**CORPS, "nom": "  Xavier  ", "organisation": " ONG ", "fonction": " Analyste "})
    c = r.json()["compte"]
    assert (c["nom"], c["organisation"], c["fonction"]) == ("Xavier", "ONG", "Analyste")


# --- Nouveau lien d'accès ---

def test_nouveau_lien_invalide_le_precedent(client, bd, regler, sans_reseau):
    regler(smtp_hote="")
    admin = _admin(client, bd)
    cree = client.post(URL, json=CORPS).json()
    premier = _jeton(cree["lien"])
    r = client.post(f"{URL}/{cree['compte']['id']}/lien")
    assert r.status_code == 200
    assert r.headers["cache-control"] == "no-store"
    corps = r.json()
    assert set(corps) == {"compte", "lien", "lien_expire_le", "courriel_envoye"}
    assert corps["compte"]["courriel"] == "xavier@ong.org" and corps["courriel_envoye"] is False
    _expire_dans_72_heures(corps["lien_expire_le"])
    second = _jeton(corps["lien"])
    assert second != premier
    (e,) = _journal(bd, "lien_acces_cree")
    assert e.acteur_id == admin.id and e.cible == f"compte:{cree['compte']['id']}" and e.details == {}
    assert premier not in json.dumps(e.details) and second not in json.dumps(e.details)
    visiteur = client.__class__(client.app, headers={"Origin": "http://localhost:3000"})
    assert visiteur.post(REINIT, json={"jeton": premier, "mot_de_passe": "choisi-par-xavier"}).status_code == 400
    assert visiteur.post(REINIT, json={"jeton": second, "mot_de_passe": "choisi-par-xavier"}).status_code == 204
    assert visiteur.post(REINIT, json={"jeton": second, "mot_de_passe": "choisi-par-xavier"}).status_code == 400


@pytest.mark.parametrize("statut", ["desactive", "en_attente", "refuse"])
def test_nouveau_lien_compte_non_actif_409(client, bd, regler, statut):
    regler()
    _admin(client, bd)
    cible = creer_compte_actif(bd, "ana@ong.org", statut=statut)
    r = client.post(f"{URL}/{cible.id}/lien")
    assert (r.status_code, r.json()) == (409, {"detail": "Lien possible seulement pour un compte actif."})
    assert bd.query(JetonReinitialisation).count() == 0
    assert _journal(bd, "lien_acces_cree") == []


def test_nouveau_lien_compte_inconnu_404(client, bd, regler):
    regler()
    _admin(client, bd)
    assert client.post(f"{URL}/9999/lien").json() == {"detail": "Compte inconnu"}


def test_nouveau_lien_apres_desactivation(client, bd, regler):
    """Un compte créé puis désactivé : son lien est supprimé et aucun nouveau lien n'est possible."""
    regler(smtp_hote="")
    _admin(client, bd)
    cree = client.post(URL, json=CORPS).json()
    assert client.post(f"{URL}/{cree['compte']['id']}/desactiver").status_code == 200
    r = client.post(f"{URL}/{cree['compte']['id']}/lien")
    assert r.status_code == 409
    visiteur = client.__class__(client.app, headers={"Origin": "http://localhost:3000"})
    jeton = _jeton(cree["lien"])
    assert visiteur.post(REINIT, json={"jeton": jeton, "mot_de_passe": "choisi-par-xavier"}).status_code == 400



def test_service_refuse_un_acteur_qui_n_est_plus_administrateur(bd, regler):
    """Rôle retiré entre le contrôle de la requête et l'écriture : refus sous le verrou des administrateurs."""
    from sahelapi import gestion_comptes

    regler(smtp_hote="")
    ancien = creer_compte_actif(bd, "ancien@sp.org")  # utilisateur
    cible = creer_compte_actif(bd, "ana@ong.org")
    with pytest.raises(gestion_comptes.AccesRefuse):
        gestion_comptes.inviter_compte(bd, "xavier@ong.org", "X", "O", "F", acteur_id=ancien.id)
    with pytest.raises(gestion_comptes.AccesRefuse):
        gestion_comptes.nouveau_lien(bd, cible, acteur_id=ancien.id)
    assert bd.query(Compte).filter_by(courriel="xavier@ong.org").count() == 0
    assert bd.query(JetonReinitialisation).count() == 0
