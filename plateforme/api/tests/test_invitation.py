"""Mise en ligne, tâche 2 : accès sur invitation.

Demande d'accès publique fermable, configuration publique, « Mot de passe oublié » sans effet quand les
courriels sont désactivés, comptes créés sur invitation et liens d'accès à usage unique imprimés par la
ligne de commande (``python -m taches.comptes inviter|lien``).
"""
import logging
import re
import socket
from datetime import datetime, timedelta, timezone

import pytest
from sqlalchemy import create_engine, inspect, text

from conftest import RACINE_API, connecter, courriels_recus, creer_compte_actif, vider_mailpit
from sahelapi import gestion_comptes
from sahelapi.confiance import NBSP
from sahelapi.modeles import Compte, EntreeJournal, JetonReinitialisation, Tentative
from sahelapi.securite import empreinte
from taches import comptes

DEMANDE = "/api/v1/auth/demande-acces"
OUBLI = "/api/v1/auth/mot-de-passe-oublie"
REINIT = "/api/v1/auth/reinitialiser"
CONFIGURATION = "/api/v1/configuration"
APERCU = "/api/v1/admin/apercu"
CORPS = {"nom": "Ana", "organisation": "ONG", "fonction": "Analyste", "motif": "Programmation",
         "courriel": "ana@ong.org"}

MESSAGE_DEMANDE_FERMEE = (
    f"Les demandes d'accès en ligne sont fermées pour le moment{NBSP}: la plateforme est ouverte sur "
    "invitation de l'équipe SahelPredict. Pour toute question, contactez la personne qui vous a "
    "communiqué cette adresse."
)
MESSAGE_COURRIELS_DESACTIVES = (
    f"L'envoi de courriels n'est pas encore en service{NBSP}: pour recevoir un lien de réinitialisation, "
    "contactez l'administrateur de la plateforme."
)
MESSAGE_APERCU = (
    f"Courriels désactivés{NBSP}: aucun serveur d'envoi n'est configuré, aucun courriel ne part (accès, "
    f"réinitialisation, publications). Lien d'accès ou de réinitialisation{NBSP}: "
    "python -m taches.comptes lien COURRIEL."
)
ENTETE_LIEN = f"Lien à transmettre par vos propres moyens (usage unique, valable 72 heures){NBSP}:"
INVITER = ["inviter", "x@ong.org", "--nom", "Xavier", "--organisation", "ONG", "--fonction", "Analyste"]
VARIABLES = ("ENVIRONNEMENT", "SMTP_HOTE", "SMTP_PORT", "SMTP_SECURITE", "SMTP_UTILISATEUR",
             "SMTP_MOT_DE_PASSE", "DEMANDE_ACCES_OUVERTE", "URL_WEB")


# --- Aides ---

@pytest.fixture
def regler(monkeypatch):
    """Change des réglages par l'environnement le temps d'un test : ``regler(smtp_hote="")``."""
    from sahelapi import config

    for nom in VARIABLES:
        monkeypatch.delenv(f"SAHELPREDICT_{nom}", raising=False)

    def changer(**valeurs):
        for cle, valeur in valeurs.items():
            monkeypatch.setenv(f"SAHELPREDICT_{cle.upper()}", str(valeur))
        config.reglages.cache_clear()

    config.reglages.cache_clear()
    yield changer
    config.reglages.cache_clear()


@pytest.fixture
def sans_reseau(monkeypatch):
    """Toute ouverture de connexion fait échouer le test."""
    def interdit(*args, **kwargs):
        pytest.fail("Connexion réseau ouverte alors qu'aucun courriel ne devait partir.")

    monkeypatch.setattr(socket, "create_connection", interdit)


def _lien_imprime(sortie: str, url_web: str = "http://localhost:3000") -> tuple[str, str]:
    """(lien, jeton) d'une sortie de ``inviter`` ou ``lien`` : l'en-tête, puis le lien seul sur sa ligne."""
    lignes = sortie.splitlines()
    assert ENTETE_LIEN in lignes, sortie
    lien = lignes[lignes.index(ENTETE_LIEN) + 1]
    trouve = re.fullmatch(re.escape(url_web) + r"/reinitialiser\?jeton=([A-Za-z0-9_-]{40,})", lien)
    assert trouve, lien
    return lien, trouve.group(1)


def _journal(bd, action: str) -> list[EntreeJournal]:
    bd.expire_all()
    return bd.query(EntreeJournal).filter_by(action=action).order_by(EntreeJournal.id).all()


# --- Demande d'accès fermable ---

def test_demande_acces_fermee(client, bd, regler):
    regler(demande_acces_ouverte="false")
    r = client.post(DEMANDE, json=CORPS)
    assert r.status_code == 403 and r.json() == {"detail": MESSAGE_DEMANDE_FERMEE}
    # Refus avant toute validation du corps, toute limitation et toute écriture.
    assert client.post(DEMANDE, json={}).status_code == 403
    for _ in range(7):  # au-delà de la limite (5 par heure) : toujours 403, jamais 429
        assert client.post(DEMANDE, json=CORPS).status_code == 403
    assert bd.query(Compte).count() == 0
    assert bd.query(Tentative).count() == 0
    assert bd.query(EntreeJournal).count() == 0


def test_demande_acces_ouverte_par_defaut(client, bd, regler):
    regler()
    r = client.post(DEMANDE, json=CORPS)
    assert r.status_code == 202
    assert r.json() == {"message": "Votre demande a été enregistrée. Vous recevrez un courriel après son examen."}
    assert bd.query(Compte).filter_by(courriel="ana@ong.org", statut="en_attente").count() == 1


# --- Configuration publique ---

def test_configuration_publique(client, regler):
    regler()
    r = client.get(CONFIGURATION)  # sans session
    assert r.status_code == 200
    assert r.json() == {"demande_acces_ouverte": True, "courriels_actifs": True,
                        "message_demande_fermee": None, "message_courriels_desactives": None}
    regler(demande_acces_ouverte="false", smtp_hote="")
    assert client.get(CONFIGURATION).json() == {
        "demande_acces_ouverte": False, "courriels_actifs": False,
        "message_demande_fermee": MESSAGE_DEMANDE_FERMEE,
        "message_courriels_desactives": MESSAGE_COURRIELS_DESACTIVES,
    }
    # Origine étrangère : lecture seule, comme /sante.
    assert client.get(CONFIGURATION, headers={"Origin": "https://exemple.org"}).status_code == 200


# --- Mot de passe oublié sans courriels ---

def test_oubli_sans_courriels_ne_cree_pas_de_jeton(client, bd, regler, sans_reseau):
    """Point 2 de la relecture : le lien que l'administrateur vient de remettre reste valable."""
    regler(smtp_hote="")
    compte = creer_compte_actif(bd, "ana@ong.org")
    jeton = gestion_comptes.lien_acces(bd, compte).rpartition("jeton=")[2]
    r = client.post(OUBLI, json={"courriel": "ana@ong.org"})
    assert r.status_code == 202
    assert r.json() == {"message": "Si un compte actif correspond à cette adresse, un courriel contenant "
                                   "un lien de réinitialisation vient d'être envoyé."}
    bd.expire_all()
    (seul,) = bd.query(JetonReinitialisation).all()
    assert seul.empreinte == empreinte(jeton)
    assert client.post(REINIT, json={"jeton": jeton, "mot_de_passe": "choisi-par-ana-12"}).status_code == 204
    assert connecter(client, "ana@ong.org", "choisi-par-ana-12").status_code == 200


def test_oubli_avec_courriels_remplace_le_jeton(client, bd, regler):
    """Courriels actifs (Mailpit) : comportement inchangé, le nouveau lien invalide le précédent."""
    regler()
    compte = creer_compte_actif(bd, "ana@ong.org")
    ancien = gestion_comptes.lien_acces(bd, compte).rpartition("jeton=")[2]
    assert client.post(OUBLI, json={"courriel": "ana@ong.org"}).status_code == 202
    bd.expire_all()
    (seul,) = bd.query(JetonReinitialisation).all()
    assert seul.empreinte != empreinte(ancien)
    assert client.post(REINIT, json={"jeton": ancien, "mot_de_passe": "choisi-par-ana-12"}).status_code == 400


# --- Vue d'ensemble de l'administration ---

@pytest.mark.parametrize("actifs", [False, True])
def test_apercu_signale_courriels_desactives(client, bd, regler, actifs):
    regler() if actifs else regler(smtp_hote="")
    creer_compte_actif(bd, "admin@sp.org", role="administrateur")
    connecter(client, "admin@sp.org")
    corps = client.get(APERCU).json()
    assert corps["courriels_actifs"] is actifs
    assert corps["message_courriels"] == (None if actifs else MESSAGE_APERCU)


# --- Comptes sur invitation (ligne de commande) ---

@pytest.mark.parametrize("admin", [False, True])
def test_inviter_cree_compte_actif_et_affiche_lien(client, bd, regler, capsys, admin):
    regler()
    vider_mailpit()
    assert comptes.main(INVITER + (["--admin"] if admin else [])) == 0
    sortie = capsys.readouterr()
    lien, jeton = _lien_imprime(sortie.out)
    assert sortie.err == ""
    c = bd.query(Compte).filter_by(courriel="x@ong.org").one()
    assert (c.statut, c.role) == ("actif", "administrateur" if admin else "utilisateur")
    assert (c.nom, c.organisation, c.fonction) == ("Xavier", "ONG", "Analyste")
    assert c.valide_le is not None
    j = bd.query(JetonReinitialisation).one()
    assert j.empreinte == empreinte(jeton)
    assert timedelta(hours=71, minutes=59) < j.expire_le - datetime.now(timezone.utc) <= timedelta(hours=72)
    (e,) = _journal(bd, "compte_invite")
    assert e.cible == f"compte:{c.id}" and e.acteur_id is None
    assert e.details == {"origine": "ligne_de_commande", "role": c.role}
    assert jeton not in str(e.details) and jeton not in str(e.cible)
    # Courriels actifs : le courriel d'ouverture part aussi, avec le même lien.
    (message,) = courriels_recus("x@ong.org")
    assert message["Subject"] == "Votre accès à SahelPredict est ouvert"
    assert lien in message["Text"] and "72 heures" in message["Text"]
    # Aucun mot de passe utilisable avant le choix par le lien.
    assert connecter(client, "x@ong.org", "un-mot-de-passe-long").status_code == 401
    assert client.post(REINIT, json={"jeton": jeton, "mot_de_passe": "choisi-par-xavier"}).status_code == 204
    assert connecter(client, "x@ong.org", "choisi-par-xavier").status_code == 200
    # Usage unique.
    assert client.post(REINIT, json={"jeton": jeton, "mot_de_passe": "autre-mot-de-passe"}).status_code == 400


def test_inviter_sans_courriels_imprime_le_lien(bd, regler, sans_reseau, capsys):
    regler(smtp_hote="")
    assert comptes.main(INVITER) == 0
    _, jeton = _lien_imprime(capsys.readouterr().out)
    assert bd.query(JetonReinitialisation).one().empreinte == empreinte(jeton)


def test_inviter_rend_compte_et_lien(bd, regler):
    regler(smtp_hote="")
    compte, lien = gestion_comptes.inviter(bd, " X@Ong.org ", "Xavier", "ONG", "Analyste")
    assert compte.courriel == "x@ong.org" and compte.role == "utilisateur" and compte.statut == "actif"
    assert lien.startswith("http://localhost:3000/reinitialiser?jeton=")


def test_lien_invalide_le_precedent(client, bd, regler, sans_reseau, capsys):
    regler(smtp_hote="")
    assert comptes.main(INVITER) == 0
    _, premier = _lien_imprime(capsys.readouterr().out)
    assert comptes.main(["lien", " X@ONG.org "]) == 0
    sortie = capsys.readouterr()
    _, second = _lien_imprime(sortie.out)
    assert sortie.err == "" and second != premier
    (e,) = _journal(bd, "lien_acces_cree")
    c = bd.query(Compte).filter_by(courriel="x@ong.org").one()
    assert e.cible == f"compte:{c.id}" and e.details == {"origine": "ligne_de_commande"}
    assert premier not in str(e.details) and second not in str(e.details)
    assert client.post(REINIT, json={"jeton": premier, "mot_de_passe": "choisi-par-xavier"}).status_code == 400
    assert client.post(REINIT, json={"jeton": second, "mot_de_passe": "choisi-par-xavier"}).status_code == 204


@pytest.mark.parametrize("statut", ["en_attente", "refuse", "desactive"])
def test_lien_refuse_compte_non_actif(bd, regler, capsys, statut):
    regler()
    creer_compte_actif(bd, "x@ong.org", statut=statut)
    assert comptes.main(["lien", "x@ong.org"]) == 1
    sortie = capsys.readouterr()
    assert sortie.err == f"Erreur{NBSP}: Lien possible seulement pour un compte actif.\n"
    assert "jeton=" not in sortie.out
    assert bd.query(JetonReinitialisation).count() == 0
    assert _journal(bd, "lien_acces_cree") == []


def test_lien_compte_inconnu(bd, regler, capsys):
    regler()
    assert comptes.main(["lien", "absent@ong.org"]) == 1
    assert capsys.readouterr().err == f"Erreur{NBSP}: Aucun compte pour absent@ong.org.\n"


def test_inviter_courriel_existant_refuse(bd, regler, capsys):
    regler()
    creer_compte_actif(bd, "x@ong.org", statut="en_attente")
    assert comptes.main(INVITER) == 1
    sortie = capsys.readouterr()
    assert sortie.err == f"Erreur{NBSP}: Un compte existe déjà pour x@ong.org.\n"
    assert "jeton=" not in sortie.out
    assert bd.query(Compte).count() == 1 and bd.query(JetonReinitialisation).count() == 0
    assert _journal(bd, "compte_invite") == []


def test_inviter_courriel_invalide(bd, regler, capsys):
    regler()
    assert comptes.main(["inviter", "pas-un-courriel", "--nom", "X", "--organisation", "O",
                         "--fonction", "F"]) == 1
    assert capsys.readouterr().err == f"Erreur{NBSP}: Courriel invalide.\n"
    assert bd.query(Compte).count() == 0


def test_inviter_garde_fou(bd, regler, sans_reseau, capsys, caplog):
    """Hôte SMTP non local et adresse web locale : aucun envoi (garde-fou de la tâche 1), mais le compte est
    créé et le lien imprimé ; le journal donne le type de l'erreur, jamais le texte ni le lien."""
    regler(smtp_hote="smtp.exemple.org", url_web="http://localhost:3000")
    with caplog.at_level(logging.INFO):
        assert comptes.main(INVITER) == 0
    _, jeton = _lien_imprime(capsys.readouterr().out)
    assert bd.query(Compte).filter_by(courriel="x@ong.org", statut="actif").count() == 1
    assert any("AdresseWebLocale" in e.getMessage() for e in caplog.records if e.levelno >= logging.WARNING)
    for marqueur in ("Bonjour", "jeton=", jeton):
        assert marqueur not in caplog.text


# --- Migration 0008 (actions du journal) ---

def test_migration_0008_montee_et_descente(monkeypatch):
    """0007 -> 0008 admet « compte_invite » et « lien_acces_cree » dans le journal ; la descente retire ces
    entrées puis rétablit la contrainte d'origine."""
    from alembic import command
    from alembic.config import Config
    from sqlalchemy.engine import make_url
    from sqlalchemy.exc import IntegrityError

    from sahelapi import config
    from tests.conftest import URL_TEST, base_de_test_valide

    nom = "sahelpredict_migration_test"
    url = make_url(URL_TEST).set(database=nom)
    assert base_de_test_valide(url.render_as_string(hide_password=False))
    admin = create_engine(make_url(URL_TEST).set(database="postgres"), isolation_level="AUTOCOMMIT")
    with admin.connect() as cx:
        cx.execute(text(f'DROP DATABASE IF EXISTS "{nom}"'))
        cx.execute(text(f'CREATE DATABASE "{nom}"'))
    monkeypatch.setenv("SAHELPREDICT_DATABASE_URL", url.render_as_string(hide_password=False))
    config.reglages.cache_clear()
    moteur = create_engine(url)
    inserer = text("INSERT INTO journal_audit (action, cible, details) VALUES (:a, 'compte:1', '{}'::jsonb)")
    try:
        cfg = Config(str(RACINE_API / "alembic.ini"))
        cfg.set_main_option("script_location", str(RACINE_API / "migrations"))
        command.upgrade(cfg, "0007")
        with pytest.raises(IntegrityError), moteur.begin() as cx:
            cx.execute(inserer, {"a": "compte_invite"})
        command.upgrade(cfg, "0008")
        with moteur.begin() as cx:
            for action in ("compte_valide", "compte_invite", "lien_acces_cree"):
                cx.execute(inserer, {"a": action})
        command.downgrade(cfg, "0007")
        with moteur.begin() as cx:
            assert [r[0] for r in cx.execute(text("SELECT action FROM journal_audit"))] == ["compte_valide"]
            assert "journal_audit" in inspect(cx).get_table_names()
        with pytest.raises(IntegrityError), moteur.begin() as cx:
            cx.execute(inserer, {"a": "lien_acces_cree"})
        command.upgrade(cfg, "0008")
    finally:
        moteur.dispose()
        config.reglages.cache_clear()
        with admin.connect() as cx:
            cx.execute(text(f'DROP DATABASE IF EXISTS "{nom}" WITH (FORCE)'))
        admin.dispose()
