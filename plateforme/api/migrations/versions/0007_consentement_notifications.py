"""Lot 3 : preuve du consentement aux courriels de publication (loi n° 037-2026/ALP).

Revision ID: 0007
Revises: 0006
Create Date: 2026-12-11 23:30:00

Ajoute ``comptes.notifications_activees_le`` : date (UTC) de l'activation de la préférence
« courriel à chaque publication », remise à nul à la désactivation ou au désabonnement. Les comptes
existants gardent une valeur nulle : la date d'un consentement antérieur à cette migration n'est pas
connue et n'est pas inventée. Descente : la colonne est supprimée (la préférence reste).
"""
from alembic import op
import sqlalchemy as sa

revision = '0007'
down_revision = '0006'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column('comptes', sa.Column('notifications_activees_le', sa.DateTime(timezone=True), nullable=True))


def downgrade() -> None:
    op.drop_column('comptes', 'notifications_activees_le')
