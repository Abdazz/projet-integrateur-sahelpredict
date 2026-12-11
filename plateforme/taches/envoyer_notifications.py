"""Relance de l'envoi des courriels de publication (lignes en attente ou en échec).

Exécution : ``python -m taches.envoyer_notifications`` (depuis plateforme/). Traite les lignes
``en_attente`` et les ``echec`` à moins de 3 tentatives (une tentative par ligne et par passage), puis
imprime le bilan ; code de sortie 0, même s'il reste des échecs (ils sont visibles dans la vue
d'ensemble de l'administration). Si le serveur SMTP n'est pas local alors que l'adresse web l'est
(``SAHELPREDICT_URL_WEB`` ou ``SAHELPREDICT_ORIGINE_WEB`` sur localhost ou 127.0.0.1), rien n'est
envoyé, les lignes restent en attente et le bilan imprimé le dit. Peut tourner en même temps que l'envoi déclenché par « Publier » :
une ligne n'est jamais traitée par deux passages à la fois (verrou ``FOR UPDATE SKIP LOCKED``).

Remise « au moins une fois » : un arrêt ou un échec de validation après l'acceptation du courriel par
le serveur SMTP laisse la ligne à traiter ; la relance renvoie alors le courriel avec un nouveau jeton
et le lien du premier courriel répond « Lien invalide ou expiré. ».
"""
from sahelapi import notifications
from sahelapi.confiance import NBSP


def message(bilan: notifications.BilanEnvoi) -> str:
    if bilan.refus is not None:
        return (f"Courriels de publication{NBSP}: envoi refusé ({bilan.refus}){NBSP}: serveur SMTP non local et "
                "adresse web locale (SAHELPREDICT_URL_WEB ou SAHELPREDICT_ORIGINE_WEB). "
                "Les courriels restent en attente.")
    return (f"Courriels de publication{NBSP}: {bilan.envoyees} envoyé(s), {bilan.echecs} en échec, "
            f"{bilan.ignorees} ignoré(s).")


def main() -> int:
    from sahelapi import db

    with db.SessionLocal() as session:
        bilan = notifications.envoyer_en_attente(session)
    print(message(bilan))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
