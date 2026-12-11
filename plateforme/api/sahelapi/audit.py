"""Journal d'audit : enregistrement des événements sensibles (connexions, comptes, publications).

Le journal ne contient jamais de secret (mot de passe, jeton) ni de courriel dans ``cible`` ;
``details`` est vérifié à toutes les profondeurs. L'identifiant de l'acteur est conservé sans clé
étrangère : il survit à la suppression du compte (il ne désigne alors plus personne).
"""
from sqlalchemy.orm import Session

from .modeles import ACTIONS_JOURNAL, EntreeJournal

ACTIONS: tuple[str, ...] = ACTIONS_JOURNAL
CLES_INTERDITES = frozenset(
    {"mot_de_passe", "mdp", "hash_mdp", "jeton", "actuel", "nouveau", "password", "token"}
)


def _contient_cle_interdite(valeur: object) -> bool:
    if isinstance(valeur, dict):
        return any(
            str(cle).lower() in CLES_INTERDITES or _contient_cle_interdite(v)
            for cle, v in valeur.items()
        )
    if isinstance(valeur, (list, tuple, set)):
        return any(_contient_cle_interdite(v) for v in valeur)
    return False


def journaliser(
    bd: Session, action: str, *, acteur_id: int | None = None, cible: str | None = None,
    details: dict | None = None, ip: str | None = None,
) -> None:
    """Ajoute une entrée au journal SANS valider la transaction (l'appelant valide).

    Politique fail-closed (décision d'équipe) : l'entrée est validée dans la même transaction que
    l'événement qu'elle décrit, sans point de sauvegarde ; si l'insertion échoue, l'opération
    échoue aussi plutôt que de se produire sans trace.
    """
    if action not in ACTIONS:
        raise ValueError(f"Action de journal inconnue : {action!r}")
    details = details or {}
    if _contient_cle_interdite(details):
        raise ValueError("Les détails du journal ne doivent contenir aucun secret.")
    bd.add(EntreeJournal(
        acteur_id=acteur_id, action=action, cible=cible, details=details,
        ip=ip[:45] if ip else None,
    ))
