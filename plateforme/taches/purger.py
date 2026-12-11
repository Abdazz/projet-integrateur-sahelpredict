"""Purge des données anciennes (politique de confidentialité).

Exécution : ``python -m taches.purger`` (depuis plateforme/), par exemple une fois par mois. Code de sortie : 1 si une
demande refusée ancienne n'a pas pu être supprimée (le bilan dit combien), sinon 0.

- Demandes d'accès refusées depuis plus de 30 jours (``refuse_le``, ou ``cree_le`` s'il est nul) :
  compte supprimé par ``gestion_comptes.supprimer`` (ses tentatives aussi, et son courriel retiré
  des détails du journal), l'entrée « compte_supprime » portant ``origine = "purge"``.
  Une erreur sur un compte (par exemple ``CompteInconnu`` si un administrateur vient de le
  supprimer) n'interrompt pas la purge : elle est comptée (``comptes_en_erreur``) et la purge continue.
- Tentatives (connexion, demande d'accès, mot de passe oublié, désabonnement : adresse IP et
  courriel), entrées du journal d'audit et journal d'envoi des courriels de publication
  (``notifications``, sans contenu) de plus de 12 mois ; sessions expirées (sans usage, et donc
  toutes celles de plus de 12 mois).

Les comptes dont la suppression a été demandée ne sont jamais supprimés ici : un administrateur
examine la demande et supprime le compte depuis l'espace d'administration (ou ``taches.comptes``).
"""
import logging
from datetime import datetime, timedelta, timezone

from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from sahelapi import gestion_comptes
from sahelapi.confiance import NBSP
from sahelapi.modeles import Compte, EntreeJournal, Notification, SessionCompte, Tentative

journal = logging.getLogger(__name__)

DUREE_CONSERVATION = timedelta(days=365)
DUREE_CONSERVATION_REFUS = timedelta(days=30)


def _supprimer_refus_anciens(bd: Session, maintenant: datetime) -> tuple[int, int]:
    """(comptes supprimés, comptes en erreur) ; chaque suppression est validée seule."""
    limite = maintenant - DUREE_CONSERVATION_REFUS
    ids = bd.execute(
        select(Compte.id).where(
            Compte.statut == "refuse", func.coalesce(Compte.refuse_le, Compte.cree_le) < limite,
        ).order_by(Compte.id)
    ).scalars().all()
    supprimes = erreurs = 0
    for id_ in ids:
        compte = bd.get(Compte, id_)
        if compte is None:
            continue
        try:
            gestion_comptes.supprimer(bd, compte, origine="purge")  # annule sa transaction en cas d'erreur
            supprimes += 1
        except Exception as e:  # noqa: BLE001 : un compte en erreur n'interrompt pas la purge
            bd.rollback()
            journal.warning(f"Purge{NBSP}: compte n°{NBSP}%s non supprimé (%s)", id_, type(e).__name__)
            erreurs += 1
    return supprimes, erreurs


def purger(bd: Session, maintenant: datetime | None = None) -> dict[str, int]:
    """Supprime et valide ; renvoie le nombre de lignes supprimées par catégorie (et les comptes en erreur)."""
    maintenant = maintenant or datetime.now(timezone.utc)
    comptes_refuses, comptes_en_erreur = _supprimer_refus_anciens(bd, maintenant)
    ancien = maintenant - DUREE_CONSERVATION
    tentatives = bd.execute(delete(Tentative).where(Tentative.le < ancien)).rowcount
    sessions = bd.execute(delete(SessionCompte).where(SessionCompte.expire_le < maintenant)).rowcount
    entrees = bd.execute(delete(EntreeJournal).where(EntreeJournal.le < ancien)).rowcount
    notifications = bd.execute(delete(Notification).where(Notification.cree_le < ancien)).rowcount
    bd.commit()
    return {"comptes_refuses": comptes_refuses, "comptes_en_erreur": comptes_en_erreur,
            "tentatives": tentatives, "sessions": sessions, "journal": entrees, "notifications": notifications}


def main() -> int:
    """Purge et imprime le bilan. Code de sortie (la tâche est planifiée) : 1 si au moins une demande refusée
    ancienne n'a pas pu être supprimée (``comptes_en_erreur``), sinon 0 ; le bilan imprimé est le même."""
    from sahelapi import db

    with db.SessionLocal() as session:
        r = purger(session)
    print(
        f"Purge{NBSP}: {r['comptes_refuses']} demande(s) refusée(s) depuis plus de 30 jours, "
        f"{r['tentatives']} tentative(s) de plus de 12 mois, {r['sessions']} session(s) expirée(s), "
        f"{r['journal']} entrée(s) de journal et {r['notifications']} envoi(s) de courriel de plus de "
        "12 mois supprimés."
    )
    if r["comptes_en_erreur"]:
        print(f"Attention{NBSP}: {r['comptes_en_erreur']} demande(s) refusée(s) non supprimée(s) "
              "(compte modifié ou supprimé entre-temps).")
    return 1 if r["comptes_en_erreur"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
