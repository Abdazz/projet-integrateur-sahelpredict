"""Mise en ligne : comptes sur invitation et liens d'accès dans le journal d'audit.

Revision ID: 0008
Revises: 0007
Create Date: 2026-12-11 23:59:00

La plateforme est ouverte sur invitation : l'administrateur crée les comptes et obtient leurs liens
d'accès en ligne de commande (``python -m taches.comptes inviter|lien``). Ces deux opérations sont
journalisées (« compte_invite », « lien_acces_cree »), ce qui élargit la contrainte
``ck_journal_audit_action``. Descente : les entrées de ces deux actions sont supprimées, puis la
contrainte reprend ses quatorze actions d'origine.
"""
from alembic import op

revision = '0008'
down_revision = '0007'
branch_labels = None
depends_on = None

AVANT = (
    "connexion_reussie", "connexion_echouee", "deconnexion_partout", "demande_acces", "compte_valide",
    "compte_refuse", "compte_desactive", "compte_reactive", "role_change", "compte_supprime",
    "mot_de_passe_reinitialise", "preparation_lancee", "publication_publiee", "publication_abandonnee",
)
AJOUTEES = ("compte_invite", "lien_acces_cree")
APRES = AVANT + AJOUTEES


def _condition(actions: tuple[str, ...]) -> str:
    return "action IN (" + ", ".join(f"'{a}'" for a in actions) + ")"


def upgrade() -> None:
    op.drop_constraint('ck_journal_audit_action', 'journal_audit', type_='check')
    op.create_check_constraint('ck_journal_audit_action', 'journal_audit', _condition(APRES))


def downgrade() -> None:
    op.execute("DELETE FROM journal_audit WHERE " + _condition(AJOUTEES))
    op.drop_constraint('ck_journal_audit_action', 'journal_audit', type_='check')
    op.create_check_constraint('ck_journal_audit_action', 'journal_audit', _condition(AVANT))
