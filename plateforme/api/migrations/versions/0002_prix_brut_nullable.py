"""Le prix brut peut être absent (grille mensuelle complète, mois sans relevé).

Revision ID: 0002
Revises: 0001
Create Date: 2026-12-11 08:00:00
"""
from alembic import op
import sqlalchemy as sa

revision = '0002'
down_revision = '0001'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.alter_column('prix', 'prix_brut', existing_type=sa.Float(), nullable=True)


def downgrade() -> None:
    op.execute("DELETE FROM prix WHERE prix_brut IS NULL")
    op.alter_column('prix', 'prix_brut', existing_type=sa.Float(), nullable=False)
