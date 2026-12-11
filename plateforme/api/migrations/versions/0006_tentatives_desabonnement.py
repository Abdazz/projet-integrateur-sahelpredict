"""Lot 3 : limitation des tentatives de désabonnement (route publique).

Revision ID: 0006
Revises: 0005
Create Date: 2026-12-11 22:00:00

Le désabonnement des courriels de publication est une route publique : ses tentatives sont limitées
comme celles des autres routes publiques, ce qui demande le type « desabonnement » dans la table
``tentatives``. Descente : les tentatives de ce type sont supprimées, puis la contrainte reprend
ses trois types d'origine.
"""
from alembic import op

revision = '0006'
down_revision = '0005'
branch_labels = None
depends_on = None

AVANT = ('connexion', 'demande_acces', 'mot_de_passe_oublie')
APRES = AVANT + ('desabonnement',)


def _condition(types: tuple[str, ...]) -> str:
    return "type IN (" + ", ".join(f"'{t}'" for t in types) + ")"


def upgrade() -> None:
    op.drop_constraint('ck_tentatives_type', 'tentatives', type_='check')
    op.create_check_constraint('ck_tentatives_type', 'tentatives', _condition(APRES))


def downgrade() -> None:
    op.execute("DELETE FROM tentatives WHERE type = 'desabonnement'")
    op.drop_constraint('ck_tentatives_type', 'tentatives', type_='check')
    op.create_check_constraint('ck_tentatives_type', 'tentatives', _condition(AVANT))
