"""Relance de l'envoi des courriels de publication (lignes en attente ou en échec).

Exécution : ``python -m taches.envoyer_notifications`` (depuis plateforme/). Traite les lignes
``en_attente`` et les ``echec`` à moins de 3 tentatives (une tentative par ligne et par passage), puis
imprime le bilan. Peut tourner en même temps que l'envoi déclenché par « Publier » : une ligne n'est
jamais traitée par deux passages à la fois (verrou ``FOR UPDATE SKIP LOCKED``).

Code de sortie (la tâche est planifiée : un code non nul signale qu'il faut regarder) :

- 0 : tout ce qui a été tenté est parti, ou il n'y avait rien à envoyer ; 0 aussi quand les courriels
  sont désactivés (aucun serveur SMTP configuré, état normal tant que ``secrets/smtp.env`` n'existe
  pas), avec une ligne qui le dit ;
- 1 : au moins une ligne en échec pendant ce passage (elle sera retentée, 3 fois au plus, et reste visible
  dans la vue d'ensemble de l'administration) ;
- 2 : envoi refusé par le garde-fou, serveur SMTP non local alors que l'adresse web l'est
  (``SAHELPREDICT_URL_WEB`` ou ``SAHELPREDICT_ORIGINE_WEB`` sur la machine locale) ; rien n'est envoyé et
  les lignes restent en attente.

Remise « au moins une fois » : un arrêt ou un échec de validation après l'acceptation du courriel par
le serveur SMTP laisse la ligne à traiter ; la relance renvoie alors le courriel avec un nouveau jeton
et le lien du premier courriel répond « Lien invalide ou expiré. ».
"""
from sahelapi import notifications
from sahelapi.confiance import NBSP


def message(bilan: notifications.BilanEnvoi) -> str:
    if bilan.refus == "CourrielsDesactives":
        return f"Courriels de publication{NBSP}: envoi désactivé (aucun serveur SMTP configuré)."
    if bilan.refus is not None:
        return (f"Courriels de publication{NBSP}: envoi refusé ({bilan.refus}){NBSP}: serveur SMTP non local et "
                "adresse web locale (SAHELPREDICT_URL_WEB ou SAHELPREDICT_ORIGINE_WEB). "
                "Les courriels restent en attente.")
    return (f"Courriels de publication{NBSP}: {bilan.envoyees} envoyé(s), {bilan.echecs} en échec, "
            f"{bilan.ignorees} ignoré(s).")


def code_de_sortie(bilan: notifications.BilanEnvoi) -> int:
    """0 : tout ce qui a été tenté est parti (ou rien à faire, ou courriels désactivés) ; 1 : au moins un
    échec ; 2 : envoi refusé par le garde-fou."""
    if bilan.refus == "CourrielsDesactives":
        return 0
    if bilan.refus is not None:
        return 2
    return 1 if bilan.echecs > 0 else 0


def main() -> int:
    from sahelapi import db

    with db.SessionLocal() as session:
        bilan = notifications.envoyer_en_attente(session)
    print(message(bilan))
    return code_de_sortie(bilan)


if __name__ == "__main__":
    raise SystemExit(main())
