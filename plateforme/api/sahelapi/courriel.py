"""Envoi de courriels par SMTP.

- Démonstration locale : Mailpit (``localhost:1025`` ou ``mailpit:1025``), en clair.
- Production : serveur SMTP externe, chiffré par STARTTLS (port 587) ou TLS implicite (port 465), avec
  identifiants ; certificat du serveur toujours vérifié (``_contexte_tls``) ; jamais de repli en clair.
- Sans serveur configuré (``courriels_actifs`` faux) : ``CourrielsDesactives``, aucune connexion.

Garde-fou des liens (``controler_adresses``), appliqué à chaque courriel : si le serveur SMTP n'est pas
local alors que l'adresse web (``url_web`` ou ``origine_web``) l'est, aucun courriel ne part (de vrais
destinataires recevraient des liens inutilisables).

Ni le texte d'un courriel ni ses liens ne sont journalisés : seul le type d'une erreur l'est.
"""
import logging
import smtplib
import ssl
from datetime import datetime, timezone
from email.message import EmailMessage
from email.utils import format_datetime, make_msgid

from .config import HOTES_WEB_LOCAUX, domaine_courriel, hote_web_local, reglages  # noqa: F401 (HOTES_WEB_LOCAUX réexporté)

journal = logging.getLogger(__name__)

DELAI_SECONDES = 10
# Serveurs SMTP de la machine ou de la pile de démonstration (comparaison exacte après strip().lower()).
HOTES_SMTP_LOCAUX = ("localhost", "127.0.0.1", "::1", "mailpit")


class CourrielsDesactives(Exception):
    """Aucun serveur SMTP configuré (``SAHELPREDICT_SMTP_HOTE`` vide ou absent en production)."""


class AdresseWebLocale(Exception):
    """Serveur SMTP non local, mais adresse web locale : les liens du courriel seraient inutilisables."""


class IdentifiantsSansChiffrement(Exception):
    """Identifiants SMTP configurés sans chiffrement (``smtp_securite == "aucune"``) : ils passeraient en
    clair. Refusé dans tous les environnements, avant toute connexion."""


def _contexte_tls() -> ssl.SSLContext:
    """Contexte TLS du client : autorités du système, nom d'hôte vérifié (remplacé dans les tests)."""
    return ssl.create_default_context()


def controler_adresses() -> None:
    """Lève ``AdresseWebLocale`` si le serveur SMTP n'est pas local et que ``url_web`` ou ``origine_web``
    désigne la machine locale. Les adresses sont analysées (hôte exact), pas cherchées par sous-chaîne :
    ``https://localhost.exemple.org`` est publique, ``http://[::1]:3000`` est locale."""
    r = reglages()
    if r.smtp_hote is None or r.smtp_hote.strip().lower() in HOTES_SMTP_LOCAUX:
        return
    if any(hote_web_local(adresse) for adresse in (r.url_web, r.origine_web)):
        raise AdresseWebLocale("Serveur SMTP non local et adresse web locale.")


def envoyer(destinataire: str, sujet: str, texte: str, entetes: dict[str, str] | None = None) -> None:
    """Envoie un courriel texte ; lève une exception en cas d'échec ou de refus.

    ``CourrielsDesactives`` sans serveur configuré, puis ``AdresseWebLocale`` (``controler_adresses``), puis
    ``IdentifiantsSansChiffrement`` (utilisateur SMTP fourni sans STARTTLS ni TLS, quel que soit
    l'environnement), tous avant toute connexion : un mot de passe SMTP ne passe jamais en clair. ``entetes`` : en-têtes supplémentaires (par exemple ``List-Unsubscribe``).
    """
    r = reglages()
    if not r.courriels_actifs:
        raise CourrielsDesactives("Aucun serveur SMTP configuré.")
    controler_adresses()
    if r.smtp_utilisateur is not None and r.smtp_securite not in ("starttls", "tls"):
        raise IdentifiantsSansChiffrement("Identifiants SMTP sans STARTTLS ni TLS.")
    message = EmailMessage()
    message["From"] = r.courriel_expediteur
    message["To"] = destinataire
    message["Subject"] = sujet
    message["Date"] = format_datetime(datetime.now(timezone.utc))
    message["Message-ID"] = make_msgid(domain=domaine_courriel(r.courriel_expediteur) or None)
    for nom, valeur in (entetes or {}).items():
        message[nom] = valeur
    message.set_content(texte)
    if r.smtp_securite == "tls":
        smtp = smtplib.SMTP_SSL(r.smtp_hote, r.smtp_port, timeout=DELAI_SECONDES, context=_contexte_tls())
    else:
        smtp = smtplib.SMTP(r.smtp_hote, r.smtp_port, timeout=DELAI_SECONDES)
    with smtp:
        if r.smtp_securite == "starttls":
            smtp.ehlo()
            # Lève SMTPNotSupportedError si le serveur n'annonce pas STARTTLS : jamais de repli en clair.
            smtp.starttls(context=_contexte_tls())
            smtp.ehlo()
        if r.smtp_utilisateur is not None:
            mot_de_passe = r.smtp_mot_de_passe.get_secret_value() if r.smtp_mot_de_passe is not None else ""
            smtp.login(r.smtp_utilisateur, mot_de_passe)
        smtp.send_message(message)


def envoyer_sans_erreur(destinataire: str, sujet: str, texte: str) -> bool:
    """Comme ``envoyer`` mais n'échoue jamais : l'erreur est journalisée (son type seul, jamais le texte,
    qui peut contenir un jeton) et la fonction renvoie False. Sert quand l'échec ne doit pas changer la
    réponse faite à l'utilisateur. Courriels désactivés : simple information (état normal tant que le
    serveur SMTP n'est pas configuré)."""
    try:
        envoyer(destinataire, sujet, texte)
        return True
    except CourrielsDesactives as e:
        journal.info("Courriel non envoyé (%s)", type(e).__name__)
        return False
    except Exception as e:  # noqa: BLE001 : toute panne d'envoi doit rester silencieuse pour l'appelant
        journal.warning("Échec d'envoi d'un courriel (%s)", type(e).__name__)
        return False
