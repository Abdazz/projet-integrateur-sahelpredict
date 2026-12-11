"""Mise en ligne, tâche 1 : réglages de production contrôlés, envoi SMTP chiffré, courriels désactivés,
garde-fou des liens sur tous les courriels, nombres non finis.

Les envois chiffrés passent par un serveur SMTP factice local (``tests/faux_smtp.py``) : aucun courriel ne
quitte la machine.
"""
import logging
import shutil
import smtplib
import socket
import ssl

import pytest
from pydantic import ValidationError
from sqlalchemy import func, select

from sahelapi import courriel, gestion_comptes, notifications, publications
from sahelapi.confiance import NBSP
from sahelapi.config import Reglages
from sahelapi.exports.contexte import nombre_fr, variation_fr
from sahelapi.modeles import EntreeJournal, Notification
from sahelapi.notifications import BilanEnvoi
from taches import envoyer_notifications, essai_courriel
from tests.conftest import brouillon_synthetique, creer_compte_actif
from tests.faux_smtp import FauxSMTP, generer_certificat

ADRESSE = "https://sahelpredict.golden-technologies.com"
BASE_PRODUCTION = "postgresql+psycopg://sahelpredict:0123456789abcdef@db:5432/sahelpredict"
EXPEDITEUR = "SahelPredict <ne-pas-repondre@exemple.org>"
SMTP_COMPLET = {"smtp_hote": "smtp.exemple.org", "smtp_port": 587, "smtp_utilisateur": "u",
                "smtp_mot_de_passe": "p", "courriel_expediteur": EXPEDITEUR}
VARIABLES_SMTP = ("ENVIRONNEMENT", "SMTP_HOTE", "SMTP_PORT", "SMTP_SECURITE", "SMTP_UTILISATEUR",
                  "SMTP_MOT_DE_PASSE", "DEMANDE_ACCES_OUVERTE", "COURRIEL_EXPEDITEUR")
MSG_DESACTIVES = f"Courriels de publication{NBSP}: envoi désactivé (aucun serveur SMTP configuré)."
OUBLI = "/api/v1/auth/mot-de-passe-oublie"


# --- Aides ---

@pytest.fixture
def regler(monkeypatch):
    """Change des réglages par l'environnement le temps d'un test : ``regler(smtp_hote="")``."""
    from sahelapi import config

    for nom in VARIABLES_SMTP:
        monkeypatch.delenv(f"SAHELPREDICT_{nom}", raising=False)

    def changer(**valeurs):
        for cle, valeur in valeurs.items():
            monkeypatch.setenv(f"SAHELPREDICT_{cle.upper()}", str(valeur))
        config.reglages.cache_clear()

    config.reglages.cache_clear()
    yield changer
    config.reglages.cache_clear()


@pytest.fixture
def certificat_local(tmp_path):
    """(certificat, clé) autosignés pour localhost et 127.0.0.1, valables un jour."""
    if shutil.which("openssl") is None:
        pytest.skip("openssl absent : impossible de générer le certificat autosigné des essais TLS")
    return generer_certificat(tmp_path)


@pytest.fixture
def confiance_locale(monkeypatch, certificat_local):
    """Le client SMTP fait confiance au certificat autosigné (et à lui seul)."""
    certificat, _ = certificat_local
    monkeypatch.setattr(courriel, "_contexte_tls", lambda: ssl.create_default_context(cafile=str(certificat)))


@pytest.fixture
def sans_reseau(monkeypatch):
    """Toute ouverture de connexion fait échouer le test."""
    def interdit(*args, **kwargs):
        pytest.fail("Connexion réseau ouverte alors qu'aucun courriel ne devait partir.")

    monkeypatch.setattr(socket, "create_connection", interdit)


def _production(**valeurs) -> Reglages:
    base = {"environnement": "production", "database_url": BASE_PRODUCTION, "origine_web": ADRESSE,
            "url_web": ADRESSE, "cookie_securise": True}
    base.update(valeurs)
    return Reglages(_env_file=None, **base)


def _abonne(bd, adresse="ana@ong.org"):
    compte = creer_compte_actif(bd, adresse)
    compte.notifications_publication = True
    bd.commit()
    return compte


def _publier(bd, tmp_path):
    admin = creer_compte_actif(bd, "admin@sp.org", role="administrateur", nom="Adam Min")
    return publications.publier(bd, brouillon_synthetique(bd, tmp_path).id, admin.id, acquittement=False, ip=None)


def _lignes(bd):
    bd.expire_all()
    return list(bd.execute(select(Notification).order_by(Notification.id)).scalars())


# --- Réglages ---

def test_reglages_developpement_inchanges(regler, monkeypatch):
    r = Reglages(_env_file=None)
    assert (r.environnement, r.smtp_hote, r.smtp_port, r.smtp_securite) == ("developpement", "localhost", 1025, "aucune")
    assert r.courriels_actifs and r.demande_acces_ouverte
    assert r.smtp_utilisateur is None and r.smtp_mot_de_passe is None
    # Pile de démonstration : Mailpit en clair, inchangé.
    regler(smtp_hote="mailpit", smtp_port=1025)
    r = Reglages(_env_file=None)
    assert (r.smtp_hote, r.smtp_securite, r.courriels_actifs) == ("mailpit", "aucune", True)
    # Chaîne vide : courriels désactivés, même en développement.
    regler(smtp_hote="")
    r = Reglages(_env_file=None)
    assert r.smtp_hote is None and not r.courriels_actifs


def test_reglages_production_valides(regler):
    r = _production()
    assert r.smtp_hote is None and not r.courriels_actifs and r.demande_acces_ouverte
    r = _production(**SMTP_COMPLET)
    assert r.courriels_actifs and r.smtp_securite == "starttls"
    assert r.smtp_mot_de_passe.get_secret_value() == "p" and "p" not in repr(r.smtp_mot_de_passe)
    assert _production(**{**SMTP_COMPLET, "smtp_port": 465}).smtp_securite == "tls"
    assert _production(**{**SMTP_COMPLET, "smtp_port": 2525, "smtp_securite": "tls"}).smtp_securite == "tls"
    # Par l'environnement (comme dans le conteneur), hôte vide : courriels désactivés.
    regler(environnement="production", database_url=BASE_PRODUCTION, origine_web=ADRESSE, url_web=ADRESSE,
           cookie_securise="true", smtp_hote="", demande_acces_ouverte="false")
    r = Reglages(_env_file=None)
    assert r.environnement == "production" and not r.courriels_actifs and not r.demande_acces_ouverte


@pytest.mark.parametrize("valeurs, variable", [
    ({"cookie_securise": False}, "SAHELPREDICT_COOKIE_SECURISE"),
    ({"url_web": "http://sahelpredict.golden-technologies.com"}, "SAHELPREDICT_URL_WEB"),
    ({"url_web": "https://localhost"}, "SAHELPREDICT_URL_WEB"),
    ({"url_web": "https://127.0.0.1:3000"}, "SAHELPREDICT_URL_WEB"),
    ({"origine_web": "http://sahelpredict.golden-technologies.com"}, "SAHELPREDICT_ORIGINE_WEB"),
    ({"origine_web": "https://localhost"}, "SAHELPREDICT_ORIGINE_WEB"),
    ({"origine_web": "https://0.0.0.0"}, "SAHELPREDICT_ORIGINE_WEB"),
    ({"url_web": "https://localhost."}, "SAHELPREDICT_URL_WEB"),
    ({"database_url": "postgresql+psycopg://sahelpredict:sahelpredict@db:5432/sahelpredict"},
     "SAHELPREDICT_DATABASE_URL"),
    ({**SMTP_COMPLET, "smtp_port": 25}, "SAHELPREDICT_SMTP_PORT"),
    ({**SMTP_COMPLET, "smtp_securite": "aucune"}, "SAHELPREDICT_SMTP_SECURITE"),
    ({**SMTP_COMPLET, "smtp_utilisateur": None}, "SAHELPREDICT_SMTP_UTILISATEUR"),
    ({**SMTP_COMPLET, "smtp_mot_de_passe": None}, "SAHELPREDICT_SMTP_MOT_DE_PASSE"),
    ({**SMTP_COMPLET, "courriel_expediteur": "SahelPredict <ne-pas-repondre@sahelpredict.local>"},
     "SAHELPREDICT_COURRIEL_EXPEDITEUR"),
])
def test_reglages_production_refuses(regler, valeurs, variable):
    with pytest.raises(ValidationError) as erreur:
        _production(**valeurs)
    assert variable in str(erreur.value)


def test_reglages_refuses_sans_secret_dans_le_message(regler):
    """Le message d'erreur (affiché au démarrage, donc dans les journaux) ne contient aucune valeur lue."""
    with pytest.raises(ValidationError) as erreur:
        _production(cookie_securise=False, database_url="postgresql+psycopg://sahelpredict:base-secrete@db/sp",
                    **{**SMTP_COMPLET, "smtp_mot_de_passe": "mdp-tres-secret", "smtp_port": 25})
    texte = str(erreur.value)
    assert "SAHELPREDICT_COOKIE_SECURISE" in texte and "SAHELPREDICT_SMTP_PORT" in texte
    assert "base-secrete" not in texte and "mdp-tres-secret" not in texte


def test_api_refuse_de_demarrer_avec_des_reglages_dangereux(regler):
    """Le serveur s'arrête au démarrage (et non à la première requête) en nommant la variable fautive."""
    from fastapi.testclient import TestClient

    from sahelapi.app import creer_app

    regler(environnement="production", origine_web=ADRESSE, url_web=ADRESSE, cookie_securise="false")
    with pytest.raises(ValidationError) as erreur:
        with TestClient(creer_app()):
            pass
    assert "SAHELPREDICT_COOKIE_SECURISE" in str(erreur.value)


# --- Envoi chiffré ---

def test_envoi_starttls(regler, certificat_local, confiance_locale):
    certificat, cle = certificat_local
    with FauxSMTP("starttls", certificat, cle, utilisateur="u", mot_de_passe="p") as serveur:
        regler(smtp_hote="localhost", smtp_port=serveur.port, smtp_securite="starttls", smtp_utilisateur="u",
               smtp_mot_de_passe="p", courriel_expediteur=EXPEDITEUR)
        courriel.envoyer("ana@ong.org", "Sujet", "Texte")
    (message,) = serveur.messages
    assert serveur.connexions[0] == {"tls": True, "auth": "u"}
    assert message["To"] == "ana@ong.org" and message["From"] == EXPEDITEUR
    assert message["Date"] and message["Message-ID"].endswith("@exemple.org>")


def test_envoi_tls_implicite(regler, certificat_local, confiance_locale):
    certificat, cle = certificat_local
    with FauxSMTP("tls", certificat, cle, utilisateur="u", mot_de_passe="p") as serveur:
        regler(smtp_hote="localhost", smtp_port=serveur.port, smtp_securite="tls", smtp_utilisateur="u",
               smtp_mot_de_passe="p", courriel_expediteur=EXPEDITEUR)
        courriel.envoyer("ana@ong.org", "Sujet", "Texte")
    assert len(serveur.messages) == 1
    assert serveur.connexions[0] == {"tls": True, "auth": "u"}


def test_starttls_jamais_en_clair(regler, certificat_local, confiance_locale):
    """Serveur qui n'annonce pas STARTTLS : erreur, jamais de repli en clair."""
    certificat, cle = certificat_local
    with FauxSMTP("clair", certificat, cle, starttls_annonce=False) as serveur:
        regler(smtp_hote="localhost", smtp_port=serveur.port, smtp_securite="starttls")
        with pytest.raises(smtplib.SMTPNotSupportedError):
            courriel.envoyer("ana@ong.org", "Sujet", "Texte")
    assert serveur.messages == []


@pytest.mark.parametrize("securite", [None, "aucune"])
def test_identifiants_jamais_en_clair(regler, certificat_local, securite):
    """Utilisateur SMTP sans chiffrement (déduit d'un port autre que 465 et 587, ou explicite), hors
    production : refus avant toute connexion, le mot de passe ne part jamais."""
    certificat, cle = certificat_local
    with FauxSMTP("clair", certificat, cle, utilisateur="u", mot_de_passe="p") as serveur:
        reglage = {"smtp_securite": securite} if securite else {}
        regler(smtp_hote="localhost", smtp_port=serveur.port, smtp_utilisateur="u", smtp_mot_de_passe="p",
               **reglage)
        with pytest.raises(courriel.IdentifiantsSansChiffrement):
            courriel.envoyer("ana@ong.org", "Sujet", "Texte")
        assert courriel.envoyer_sans_erreur("ana@ong.org", "Sujet", "Texte") is False
    assert serveur.messages == [] and serveur.connexions == []


def test_contexte_tls_verifie_le_certificat_et_le_nom():
    contexte = courriel._contexte_tls()
    assert contexte.check_hostname is True and contexte.verify_mode == ssl.CERT_REQUIRED


@pytest.mark.parametrize("mode", ["tls", "starttls"])
def test_certificat_non_reconnu_refuse(regler, certificat_local, mode):
    """Sans remplacer ``_contexte_tls`` : le certificat autosigné n'est pas reconnu, rien n'est envoyé."""
    certificat, cle = certificat_local
    with FauxSMTP(mode, certificat, cle) as serveur:
        regler(smtp_hote="localhost", smtp_port=serveur.port, smtp_securite=mode)
        with pytest.raises(ssl.SSLCertVerificationError):
            courriel.envoyer("ana@ong.org", "Sujet", "Texte")
    assert serveur.messages == []


# --- Courriels désactivés ---

def test_courriels_desactives(regler, sans_reseau, caplog):
    regler(smtp_hote="")
    with pytest.raises(courriel.CourrielsDesactives):
        courriel.envoyer("ana@ong.org", "Sujet", "Texte confidentiel")
    with caplog.at_level(logging.INFO):
        assert courriel.envoyer_sans_erreur("ana@ong.org", "Sujet", "Texte confidentiel") is False
    assert "CourrielsDesactives" in caplog.text and "Texte confidentiel" not in caplog.text
    assert all(e.levelno == logging.INFO for e in caplog.records if e.name == courriel.__name__)


def test_publication_sans_courriels(base_archives, tmp_path, regler, sans_reseau, capsys):
    bd = base_archives
    _abonne(bd)
    regler(smtp_hote="")
    _publier(bd, tmp_path)
    assert bd.execute(select(func.count()).select_from(Notification)).scalar_one() == 0
    (entree,) = bd.execute(select(EntreeJournal).where(EntreeJournal.action == "publication_publiee")).scalars()
    assert entree.details["notifications"] == 0
    bilan = notifications.envoyer_en_attente(bd)
    assert bilan == BilanEnvoi(refus="CourrielsDesactives")
    assert envoyer_notifications.message(bilan) == MSG_DESACTIVES
    # État normal tant que secrets/smtp.env n'existe pas : code 0, ligne explicite.
    assert envoyer_notifications.main() == 0
    assert capsys.readouterr().out == MSG_DESACTIVES + "\n"


# --- Codes de sortie de la tâche d'envoi (précision du coordinateur, valeurs de la tâche 7 : 0, 1 échec, 2 garde-fou) ---

def test_tache_envoi_rien_a_envoyer_code_0(bd, regler, capsys):
    assert envoyer_notifications.main() == 0
    assert capsys.readouterr().out == f"Courriels de publication{NBSP}: 0 envoyé(s), 0 en échec, 0 ignoré(s).\n"


def test_tache_envoi_echec_code_non_nul(base_archives, tmp_path, regler, monkeypatch, capsys):
    bd = base_archives
    _abonne(bd)
    _publier(bd, tmp_path)

    def panne(*args, **kwargs):
        raise ConnectionRefusedError("détail")

    monkeypatch.setattr(courriel, "envoyer", panne)
    assert envoyer_notifications.main() == 1
    assert capsys.readouterr().out == f"Courriels de publication{NBSP}: 0 envoyé(s), 1 en échec, 0 ignoré(s).\n"


def test_tache_envoi_garde_fou_code_2(base_archives, tmp_path, regler, sans_reseau, capsys):
    bd = base_archives
    _abonne(bd)
    _publier(bd, tmp_path)
    regler(smtp_hote="smtp.exemple.org", url_web="http://localhost:3000")
    assert envoyer_notifications.main() == 2
    assert "envoi refusé (AdresseWebLocale)" in capsys.readouterr().out
    assert [l.statut for l in _lignes(bd)] == ["en_attente"]


# --- Courriel d'essai ---

def test_essai_courriel(regler, monkeypatch, capsys):
    regler(smtp_hote="")
    assert essai_courriel.main(["ana@ong.org"]) == 1
    sortie = capsys.readouterr()
    assert sortie.out + sortie.err == (
        f"Courriels désactivés{NBSP}: aucun serveur SMTP configuré (secrets/smtp.env).\n")

    regler(smtp_hote="localhost")
    envois = []
    monkeypatch.setattr(courriel, "envoyer", lambda d, s, t, entetes=None: envois.append((d, s, t)))
    assert essai_courriel.main(["ana@ong.org"]) == 0
    sortie = capsys.readouterr()
    assert sortie.out == "Courriel d'essai envoyé à ana@ong.org.\n" and sortie.err == ""
    ((destinataire, sujet, _),) = envois
    assert destinataire == "ana@ong.org" and "SahelPredict" in sujet

    def panne(*args, **kwargs):
        raise smtplib.SMTPAuthenticationError(535, b"identifiants secrets refuses")

    monkeypatch.setattr(courriel, "envoyer", panne)
    assert essai_courriel.main(["ana@ong.org"]) == 1
    sortie = capsys.readouterr()
    assert sortie.out + sortie.err == "Échec de l'envoi (SMTPAuthenticationError).\n"


# --- Garde-fou des liens sur chaque courriel ---

@pytest.mark.parametrize("cas", ["ouverture", "reinitialisation", "refus", "publication"])
def test_garde_fou_sur_chaque_courriel(request, bd, regler, sans_reseau, caplog, tmp_path, cas):
    """Serveur SMTP réel, adresse web locale : aucun courriel ne part, quel que soit son type ; l'action
    elle-même aboutit ; le journal donne le type de l'erreur, jamais le texte du courriel."""
    regler(smtp_hote="smtp.exemple.org", url_web="http://localhost:3000")
    with caplog.at_level(logging.INFO):
        if cas == "ouverture":
            compte = creer_compte_actif(bd, "ana@ong.org", statut="en_attente")
            gestion_comptes.valider(bd, compte)
            bd.refresh(compte)
            assert compte.statut == "actif"
        elif cas == "reinitialisation":
            client = request.getfixturevalue("client")
            creer_compte_actif(bd, "ana@ong.org")
            assert client.post(OUBLI, json={"courriel": "ana@ong.org"}).status_code == 202
        elif cas == "refus":
            compte = creer_compte_actif(bd, "ana@ong.org", statut="en_attente")
            gestion_comptes.refuser(bd, compte, "Motif du refus")
            bd.refresh(compte)
            assert compte.statut == "refuse"
        else:
            bd = request.getfixturevalue("base_archives")
            _abonne(bd)
            _publier(bd, tmp_path)
            assert notifications.envoyer_en_attente(bd).refus == "AdresseWebLocale"
            assert [l.statut for l in _lignes(bd)] == ["en_attente"]
    avertissements = [e for e in caplog.records if e.levelno >= logging.WARNING]
    assert any("AdresseWebLocale" in e.getMessage() for e in avertissements)
    for marqueur in ("Bonjour", "jeton=", "Motif du refus"):
        assert marqueur not in caplog.text


@pytest.mark.parametrize("adresse", [
    "http://127.0.0.1:3000/", "http://LOCALHOST:3000", "http://[::1]:3000",
    # Correctifs, tour 1 : point final, bouclage hors 127.0.0.1, adresse non spécifiée, adresse mal formée.
    "http://localhost.:3000", "http://app.localhost:3000", "http://127.0.0.2:3000", "http://0.0.0.0:3000",
    "http://[::]:3000", "http://[::ffff:127.0.0.1]:3000", "http://[::1", "pas-une-adresse",
])
def test_garde_fou_adresses_locales(regler, adresse):
    regler(smtp_hote="smtp.exemple.org", url_web=adresse, origine_web=ADRESSE)
    with pytest.raises(courriel.AdresseWebLocale):
        courriel.controler_adresses()
    regler(smtp_hote="smtp.exemple.org", url_web=ADRESSE, origine_web=adresse)
    with pytest.raises(courriel.AdresseWebLocale):
        courriel.controler_adresses()


def test_garde_fou_analyse_les_adresses(regler):
    # Faux positifs de l'ancienne comparaison par sous-chaîne : adresses publiques.
    for adresse in ("https://localhost.exemple.org", "https://exemple.org/localhost", "https://192.0.2.10",
                    "https://exemple.org.", "https://[2001:db8::1]"):
        regler(smtp_hote="smtp.exemple.org", url_web=adresse, origine_web=adresse)
        courriel.controler_adresses()
    # Hôte SMTP local, quelle que soit la casse ou les espaces : rien à contrôler.
    for hote in ("Mailpit", " localhost ", "::1"):
        regler(smtp_hote=hote, url_web="http://localhost:3000", origine_web="http://localhost:3000")
        courriel.controler_adresses()
    # Même classe d'erreur, réexportée par notifications (compatibilité du lot 3).
    assert notifications.AdresseWebLocale is courriel.AdresseWebLocale


# --- Nombres non finis ---

def test_nombre_fr_non_fini():
    assert nombre_fr(float("nan")) == "n. d."
    assert nombre_fr(float("inf"), 1) == "n. d."
    assert nombre_fr(float("-inf")) == "n. d."
    assert nombre_fr(None) == ""
    assert nombre_fr(170.5) == "171"
    for valeur in (float("nan"), float("inf"), float("-inf")):
        assert variation_fr(valeur) == "n. d."
    assert variation_fr(None) == "" and variation_fr(11.46) == "+11,5\u00a0%"
