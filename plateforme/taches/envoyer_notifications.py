"""Relance de l'envoi des courriels de publication (lignes en attente ou en échec).

Exécution : ``python -m taches.envoyer_notifications`` (depuis plateforme/). Traite les lignes
``en_attente`` et les ``echec`` à moins de 3 tentatives (une tentative par ligne et par passage), puis
imprime le bilan ; code de sortie 0, même s'il reste des échecs (ils sont visibles dans la vue
d'ensemble de l'administration). Peut tourner en même temps que l'envoi déclenché par « Publier » :
une ligne n'est jamais traitée par deux passages à la fois (verrou ``FOR UPDATE SKIP LOCKED``).

Remise « au moins une fois » : un arrêt ou un échec de validation après l'acceptation du courriel par
le serveur SMTP laisse la ligne à traiter ; la relance renvoie alors le courriel avec un nouveau jeton
et le lien du premier courriel répond « Lien invalide ou expiré. ».
"""
from sahelapi import notifications
from sahelapi.confiance import NBSP


def message(bilan: notifications.BilanEnvoi) -> str:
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
