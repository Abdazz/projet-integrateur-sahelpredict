"""Purge des données de sécurité anciennes (politique de confidentialité : journal conservé 12 mois).

Exécution : ``python -m taches.purger`` (depuis plateforme/), par exemple une fois par mois.
Supprime les tentatives (connexion, demande d'accès, mot de passe oublié : adresse IP et courriel)
de plus de 12 mois et les sessions expirées (sans usage, et donc toutes celles de plus de 12 mois).
"""
from datetime import datetime, timedelta, timezone

from sqlalchemy import delete
from sqlalchemy.orm import Session

from sahelapi.modeles import SessionCompte, Tentative

DUREE_CONSERVATION = timedelta(days=365)


def purger(bd: Session, maintenant: datetime | None = None) -> dict[str, int]:
    """Supprime et valide ; renvoie le nombre de lignes supprimées par table."""
    maintenant = maintenant or datetime.now(timezone.utc)
    tentatives = bd.execute(delete(Tentative).where(Tentative.le < maintenant - DUREE_CONSERVATION)).rowcount
    sessions = bd.execute(delete(SessionCompte).where(SessionCompte.expire_le < maintenant)).rowcount
    bd.commit()
    return {"tentatives": tentatives, "sessions": sessions}


if __name__ == "__main__":
    from sahelapi import db

    with db.SessionLocal() as session:
        r = purger(session)
    print(f"Purge : {r['tentatives']} tentative(s) de plus de 12 mois et {r['sessions']} session(s) expirée(s) supprimées.")
