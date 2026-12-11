"""Lot 2 : historique des révisions de prix (gel exact du bandeau de confiance).

Revision ID: 0004
Revises: 0003
Create Date: 2026-12-11 18:00:00

Descente : supprime la table ``revisions_prix``.
"""
from alembic import op
import sqlalchemy as sa

revision = '0004'
down_revision = '0003'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table('revisions_prix',
        sa.Column('id', sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column('market_id', sa.Integer(), nullable=False),
        sa.Column('cereale', sa.String(length=10), nullable=False),
        sa.Column('mois', sa.String(length=7), nullable=False),
        sa.Column('ancien_prix', sa.Float(), nullable=True),
        sa.Column('ancien_charge_le', sa.DateTime(timezone=True), nullable=False),
        sa.Column('nouveau_prix', sa.Float(), nullable=True),
        sa.Column('revise_le', sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index('ix_revisions_prix_cle', 'revisions_prix', ['market_id', 'cereale', 'mois'])


def downgrade() -> None:
    op.drop_index('ix_revisions_prix_cle', table_name='revisions_prix')
    op.drop_table('revisions_prix')
