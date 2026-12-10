"""Schéma initial de la plateforme (comptes, prix, publications, prévisions, sélections).

Revision ID: 0001
Revises: 
Create Date: 2026-12-10 23:20:12.562914
"""
from alembic import op
import sqlalchemy as sa


revision = '0001'
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table('comptes',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('courriel', sa.String(length=254), nullable=False),
    sa.Column('nom', sa.String(length=200), nullable=False),
    sa.Column('organisation', sa.String(length=200), nullable=False),
    sa.Column('fonction', sa.String(length=200), nullable=False),
    sa.Column('motif', sa.Text(), nullable=False),
    sa.Column('hash_mdp', sa.String(length=255), nullable=False),
    sa.Column('role', sa.String(length=20), nullable=False),
    sa.Column('statut', sa.String(length=20), nullable=False),
    sa.Column('theme', sa.String(length=10), server_default='systeme', nullable=False),
    sa.Column('cree_le', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('valide_le', sa.DateTime(timezone=True), nullable=True),
    sa.Column('suppression_demandee_le', sa.DateTime(timezone=True), nullable=True),
    sa.CheckConstraint("role IN ('utilisateur', 'administrateur')", name='ck_comptes_role'),
    sa.CheckConstraint("statut IN ('en_attente', 'actif', 'refuse', 'desactive')", name='ck_comptes_statut'),
    sa.CheckConstraint("theme IN ('systeme', 'clair', 'sombre')", name='ck_comptes_theme'),
    sa.CheckConstraint('courriel = lower(courriel)', name='ck_comptes_courriel_minuscules'),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('courriel')
    )
    op.create_table('marches',
    sa.Column('market_id', sa.Integer(), autoincrement=False, nullable=False),
    sa.Column('nom', sa.String(length=200), nullable=False),
    sa.Column('region', sa.String(length=100), nullable=False),
    sa.Column('latitude', sa.Float(), nullable=False),
    sa.Column('longitude', sa.Float(), nullable=False),
    sa.PrimaryKeyConstraint('market_id')
    )
    op.create_table('publications',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('publiee_le', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('source', sa.String(length=10), nullable=False),
    sa.Column('methode', sa.String(length=10), nullable=False),
    sa.Column('mois_origine', sa.String(length=7), nullable=False),
    sa.Column('version_modele', sa.String(length=50), nullable=True),
    sa.Column('commit', sa.String(length=40), nullable=True),
    sa.Column('empreinte_modele', sa.String(length=64), nullable=True),
    sa.Column('empreinte_donnees', sa.String(length=64), nullable=True),
    sa.Column('fichier_source', sa.String(length=300), nullable=True),
    sa.CheckConstraint("methode IN ('modele', 'naive')", name='ck_publications_methode'),
    sa.CheckConstraint("source IN ('archive', 'calcul')", name='ck_publications_source'),
    sa.PrimaryKeyConstraint('id')
    )
    op.create_table('tentatives',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('type', sa.String(length=30), nullable=False),
    sa.Column('courriel', sa.String(length=254), nullable=True),
    sa.Column('ip', sa.String(length=45), nullable=False),
    sa.Column('reussie', sa.Boolean(), nullable=False),
    sa.Column('le', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.CheckConstraint("type IN ('connexion', 'demande_acces', 'mot_de_passe_oublie')", name='ck_tentatives_type'),
    sa.PrimaryKeyConstraint('id')
    )
    op.create_table('jetons_reinitialisation',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('compte_id', sa.Integer(), nullable=False),
    sa.Column('empreinte', sa.String(length=64), nullable=False),
    sa.Column('expire_le', sa.DateTime(timezone=True), nullable=False),
    sa.Column('utilise_le', sa.DateTime(timezone=True), nullable=True),
    sa.ForeignKeyConstraint(['compte_id'], ['comptes.id'], ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('empreinte')
    )
    op.create_table('previsions',
    sa.Column('publication_id', sa.Integer(), nullable=False),
    sa.Column('market_id', sa.Integer(), nullable=False),
    sa.Column('cereale', sa.String(length=10), nullable=False),
    sa.Column('horizon', sa.Integer(), nullable=False),
    sa.Column('mois_cible', sa.String(length=7), nullable=False),
    sa.Column('dernier_prix', sa.Float(), nullable=False),
    sa.Column('prevision', sa.Float(), nullable=False),
    sa.Column('borne_basse', sa.Float(), nullable=True),
    sa.Column('borne_haute', sa.Float(), nullable=True),
    sa.Column('variation_prevue', sa.Float(), nullable=True),
    sa.Column('alerte', sa.Boolean(), nullable=True),
    sa.Column('naive_corrigee', sa.Float(), nullable=True),
    sa.Column('naive', sa.Float(), nullable=False),
    sa.CheckConstraint("cereale IN ('mil', 'sorgho', 'mais')", name='ck_previsions_cereale'),
    sa.ForeignKeyConstraint(['market_id'], ['marches.market_id'], ),
    sa.ForeignKeyConstraint(['publication_id'], ['publications.id'], ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('publication_id', 'market_id', 'cereale', 'horizon')
    )
    op.create_index('ix_previsions_publication_id', 'previsions', ['publication_id'], unique=False)
    op.create_table('prix',
    sa.Column('market_id', sa.Integer(), nullable=False),
    sa.Column('cereale', sa.String(length=10), nullable=False),
    sa.Column('mois', sa.String(length=7), nullable=False),
    sa.Column('prix_brut', sa.Float(), nullable=False),
    sa.Column('prix', sa.Float(), nullable=True),
    sa.Column('fige', sa.Boolean(), nullable=False),
    sa.Column('suspect', sa.Boolean(), nullable=False),
    sa.Column('interpole', sa.Boolean(), nullable=False),
    sa.Column('charge_le', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.CheckConstraint("cereale IN ('mil', 'sorgho', 'mais')", name='ck_prix_cereale'),
    sa.ForeignKeyConstraint(['market_id'], ['marches.market_id'], ),
    sa.PrimaryKeyConstraint('market_id', 'cereale', 'mois')
    )
    op.create_index('ix_prix_marche_cereale', 'prix', ['market_id', 'cereale'], unique=False)
    op.create_table('selections',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('compte_id', sa.Integer(), nullable=False),
    sa.Column('mois_reunion', sa.String(length=7), nullable=False),
    sa.Column('market_id', sa.Integer(), nullable=False),
    sa.Column('cereale', sa.String(length=10), nullable=False),
    sa.Column('note', sa.String(length=500), server_default='', nullable=False),
    sa.Column('ajoutee_le', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.CheckConstraint("cereale IN ('mil', 'sorgho', 'mais')", name='ck_selections_cereale'),
    sa.ForeignKeyConstraint(['compte_id'], ['comptes.id'], ondelete='CASCADE'),
    sa.ForeignKeyConstraint(['market_id'], ['marches.market_id'], ),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('compte_id', 'mois_reunion', 'market_id', 'cereale', name='uq_selections_element')
    )
    op.create_table('sessions',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('compte_id', sa.Integer(), nullable=False),
    sa.Column('empreinte_jeton', sa.String(length=64), nullable=False),
    sa.Column('cree_le', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('expire_le', sa.DateTime(timezone=True), nullable=False),
    sa.ForeignKeyConstraint(['compte_id'], ['comptes.id'], ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('empreinte_jeton')
    )
    op.create_index('ix_sessions_compte_id', 'sessions', ['compte_id'], unique=False)


def downgrade() -> None:
    op.drop_index('ix_sessions_compte_id', table_name='sessions')
    op.drop_table('sessions')
    op.drop_table('selections')
    op.drop_index('ix_prix_marche_cereale', table_name='prix')
    op.drop_table('prix')
    op.drop_index('ix_previsions_publication_id', table_name='previsions')
    op.drop_table('previsions')
    op.drop_table('jetons_reinitialisation')
    op.drop_table('tentatives')
    op.drop_table('publications')
    op.drop_table('marches')
    op.drop_table('comptes')
