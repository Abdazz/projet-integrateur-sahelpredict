"""Lot 3 : marchés suivis, préférence de notification et journal d'envoi des courriels.

Revision ID: 0005
Revises: 0004
Create Date: 2026-12-11 20:00:00

Descente : supprime les tables ``notifications`` et ``favoris`` puis la colonne
``comptes.notifications_publication``.
"""
from alembic import op
import sqlalchemy as sa

revision = '0005'
down_revision = '0004'
branch_labels = None
depends_on = None

STATUTS = ('en_attente', 'envoyee', 'echec', 'ignoree')


def upgrade() -> None:
    op.add_column('comptes', sa.Column(
        'notifications_publication', sa.Boolean(), nullable=False, server_default=sa.false()))
    op.create_table('favoris',
        sa.Column('compte_id', sa.Integer(), nullable=False),
        sa.Column('market_id', sa.Integer(), nullable=False),
        sa.Column('cree_le', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.ForeignKeyConstraint(['compte_id'], ['comptes.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['market_id'], ['marches.market_id']),
        sa.PrimaryKeyConstraint('compte_id', 'market_id'),
    )
    op.create_table('notifications',
        sa.Column('id', sa.Integer(), autoincrement=True, nullable=False),
        sa.Column('publication_id', sa.Integer(), nullable=False),
        sa.Column('compte_id', sa.Integer(), nullable=False),
        sa.Column('statut', sa.String(length=12), server_default='en_attente', nullable=False),
        sa.Column('tentatives', sa.Integer(), server_default='0', nullable=False),
        sa.Column('cree_le', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('envoyee_le', sa.DateTime(timezone=True), nullable=True),
        sa.Column('erreur', sa.String(length=100), nullable=True),
        sa.Column('hash_jeton', sa.String(length=64), nullable=True),
        sa.ForeignKeyConstraint(['publication_id'], ['publications.id']),
        sa.ForeignKeyConstraint(['compte_id'], ['comptes.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('hash_jeton', name='uq_notifications_hash_jeton'),
        sa.UniqueConstraint('publication_id', 'compte_id', name='uq_notifications_publication_compte'),
        sa.CheckConstraint(
            "statut IN (" + ", ".join(f"'{s}'" for s in STATUTS) + ")", name='ck_notifications_statut'),
    )
    op.create_index('ix_notifications_compte_id', 'notifications', ['compte_id'])
    op.create_index('ix_notifications_statut', 'notifications', ['statut'])


def downgrade() -> None:
    op.drop_index('ix_notifications_statut', table_name='notifications')
    op.drop_index('ix_notifications_compte_id', table_name='notifications')
    op.drop_table('notifications')
    op.drop_table('favoris')
    op.drop_column('comptes', 'notifications_publication')
