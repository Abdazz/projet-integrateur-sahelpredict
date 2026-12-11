"""Courriel d'essai : vérifie la configuration SMTP (chiffrement, identifiants, garde-fou des liens).

Exécution : ``python -m taches.essai_courriel DESTINATAIRE`` (depuis plateforme/, ou dans le conteneur de
l'API après la création de ``secrets/smtp.env``). Code de sortie 0 si le serveur SMTP a accepté le
courriel ; 1 si les courriels sont désactivés ou si l'envoi échoue (seul le type de l'erreur est
affiché : ni identifiant ni mot de passe).
"""
import argparse
import sys

from sahelapi import courriel
from sahelapi.confiance import NBSP

SUJET = f"SahelPredict{NBSP}: courriel d'essai"
TEXTE = (
    "Bonjour,\n\nCe courriel d'essai confirme que la plateforme SahelPredict peut envoyer des courriels "
    "(ouverture d'accès, réinitialisation du mot de passe, publications).\n\n"
    "Aucune action n'est attendue de votre part.\n\nL'équipe SahelPredict\n"
)


def main(argv: list[str] | None = None) -> int:
    parseur = argparse.ArgumentParser(prog="python -m taches.essai_courriel",
                                      description="Envoie un courriel d'essai.")
    parseur.add_argument("destinataire", help="adresse qui recevra le courriel d'essai")
    args = parseur.parse_args(argv)
    try:
        courriel.envoyer(args.destinataire, SUJET, TEXTE)
    except courriel.CourrielsDesactives:
        print(f"Courriels désactivés{NBSP}: aucun serveur SMTP configuré (secrets/smtp.env).", file=sys.stderr)
        return 1
    except Exception as e:  # noqa: BLE001 : type seul, le message peut reprendre la réponse du serveur
        print(f"Échec de l'envoi ({type(e).__name__}).", file=sys.stderr)
        return 1
    print(f"Courriel d'essai envoyé à {args.destinataire}.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
