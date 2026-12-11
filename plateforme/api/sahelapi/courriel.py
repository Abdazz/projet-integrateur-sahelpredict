"""Envoi de courriels par SMTP (Mailpit en démonstration locale, aucun envoi réel)."""
import logging
import smtplib
from email.message import EmailMessage

from .config import reglages

journal = logging.getLogger(__name__)


def envoyer(destinataire: str, sujet: str, texte: str, entetes: dict[str, str] | None = None) -> None:
    """Envoie un courriel texte vers ``smtp_hote:smtp_port`` ; lève une exception en cas d'échec.

    ``entetes`` : en-têtes supplémentaires (par exemple ``List-Unsubscribe``).
    """
    r = reglages()
    message = EmailMessage()
    message["From"] = r.courriel_expediteur
    message["To"] = destinataire
    message["Subject"] = sujet
    for nom, valeur in (entetes or {}).items():
        message[nom] = valeur
    message.set_content(texte)
    with smtplib.SMTP(r.smtp_hote, r.smtp_port, timeout=10) as smtp:
        smtp.send_message(message)


def envoyer_sans_erreur(destinataire: str, sujet: str, texte: str) -> bool:
    """Comme ``envoyer`` mais n'échoue jamais : l'erreur est journalisée (sans le texte, qui peut
    contenir un jeton) et la fonction renvoie False. Sert quand l'échec ne doit pas changer la
    réponse faite à l'utilisateur."""
    try:
        envoyer(destinataire, sujet, texte)
        return True
    except Exception as e:  # noqa: BLE001 : toute panne d'envoi doit rester silencieuse pour l'appelant
        journal.warning("Échec d'envoi d'un courriel (%s)", type(e).__name__)
        return False
