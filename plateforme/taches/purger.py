"""Purge des données anciennes (politique de confidentialité).

Exécution : ``python -m taches.purger`` (depuis plateforme/), par exemple une fois par mois.

- Demandes d'accès refusées depuis plus de 30 jours (``refuse_le``, ou ``cree_le`` s'il est nul) :
  compte supprimé par ``gestion_comptes.supprimer`` (ses tentatives aussi, et son courriel retiré
  des détails du journal), l'entrée « compte_supprime » portant ``origine = "purge"``.
- Tentatives (connexion, demande d'accès, mot de passe oublié : adresse IP et courriel) et
  entrées du journal d'audit de plus de 12 mois ; sessions expirées (sans usage, et donc toutes
  celles de plus de 12 mois).

Les comptes dont la suppression a été demandée ne sont jamais supprimés ici : un administrateur
examine la demande et supprime le compte depuis l'espace d'administration (ou ``taches.comptes``).
"""
from datetime import datetime, timedelta, timezone

from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from sahelapi import gestion_comptes
from sahelapi.modeles import Compte, EntreeJournal, SessionCompte, Tentative

DUREE_CONSERVATION = timedelta(days=365)
DUREE_CONSERVATION_REFUS = timedelta(days=30)


def _supprimer_refus_anciens(bd: Session, maintenant: datetime) -> int:
    limite = maintenant - DUREE_CONSERVATION_REFUS
    ids = bd.execute(
        select(Compte.id).where(
            Compte.statut == "refuse", func.coalesce(Compte.refuse_le, Compte.cree_le) < limite,
        ).order_by(Compte.id)
    ).scalars().all()
    for id_ in ids:
        compte = bd.get(Compte, id_)
        if compte is not None:
            gestion_comptes.supprimer(bd, compte, origine="purge")
    return len(ids)


def purger(bd: Session, maintenant: datetime | None = None) -> dict[str, int]:
    """Supprime et valide ; renvoie le nombre de lignes supprimées par catégorie."""
    maintenant = maintenant or datetime.now(timezone.utc)
    comptes_refuses = _supprimer_refus_anciens(bd, maintenant)
    tentatives = bd.execute(delete(Tentative).where(Tentative.le < maintenant - DUREE_CONSERVATION)).rowcount
    sessions = bd.execute(delete(SessionCompte).where(SessionCompte.expire_le < maintenant)).rowcount
    journal = bd.execute(delete(EntreeJournal).where(EntreeJournal.le < maintenant - DUREE_CONSERVATION)).rowcount
    bd.commit()
    return {"comptes_refuses": comptes_refuses, "tentatives": tentatives, "sessions": sessions, "journal": journal}


if __name__ == "__main__":
    from sahelapi import db
    from sahelapi.confiance import NBSP

    with db.SessionLocal() as session:
        r = purger(session)
    print(
        f"Purge{NBSP}: {r['comptes_refuses']} demande(s) refusée(s) depuis plus de 30 jours, "
        f"{r['tentatives']} tentative(s) de plus de 12 mois, {r['sessions']} session(s) expirée(s) et "
        f"{r['journal']} entrée(s) de journal de plus de 12 mois supprimées."
    )
