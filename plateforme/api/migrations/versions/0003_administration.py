"""Lot 2 : statut des publications, travaux, journal d'audit, refus de comptes.

Revision ID: 0003
Revises: 0002
Create Date: 2026-12-11 12:00:00

Descente : supprime les brouillons et les publications abandonnées (et leurs prévisions, par cascade),
puis retire les colonnes et tables ajoutées. Les publications publiées sont conservées telles quelles.
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = '0003'
down_revision = '0002'
branch_labels = None
depends_on = None

ACTIONS = (
    "connexion_reussie", "connexion_echouee", "deconnexion_partout", "demande_acces", "compte_valide",
    "compte_refuse", "compte_desactive", "compte_reactive", "role_change", "compte_supprime",
    "mot_de_passe_reinitialise", "preparation_lancee", "publication_publiee", "publication_abandonnee",
)


def _dans(colonne, valeurs):
    return f"{colonne} IN ({', '.join(repr(v) for v in valeurs)})"


def upgrade() -> None:
    # Comptes : refus motivé ; tentatives : index sur la date (reliquat du lot 1).
    op.add_column('comptes', sa.Column('motif_refus', sa.String(length=500), nullable=True))
    op.add_column('comptes', sa.Column('refuse_le', sa.DateTime(timezone=True), nullable=True))
    op.create_index('ix_tentatives_le', 'tentatives', ['le'])

    # Publications : statut, dates et auteurs ; les lignes existantes sont « publiee ».
    op.add_column('publications', sa.Column('statut', sa.String(length=12), server_default='publiee', nullable=False))
    op.add_column('publications', sa.Column('cree_le', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False))
    op.add_column('publications', sa.Column('auteur_id', sa.Integer(), nullable=True))
    op.add_column('publications', sa.Column('publiee_par', sa.Integer(), nullable=True))
    op.add_column('publications', sa.Column('abandonnee_le', sa.DateTime(timezone=True), nullable=True))
    op.execute("UPDATE publications SET cree_le = publiee_le")
    op.alter_column('publications', 'publiee_le', existing_type=sa.DateTime(timezone=True),
                    existing_server_default=sa.text('now()'), nullable=True)
    op.create_foreign_key('fk_publications_auteur_id', 'publications', 'comptes', ['auteur_id'], ['id'], ondelete='SET NULL')
    op.create_foreign_key('fk_publications_publiee_par', 'publications', 'comptes', ['publiee_par'], ['id'], ondelete='SET NULL')
    op.create_check_constraint('ck_publications_statut', 'publications',
                               _dans('statut', ('brouillon', 'publiee', 'abandonnee')))
    op.create_check_constraint('ck_publications_publiee_datee', 'publications',
                               "(statut = 'publiee') = (publiee_le IS NOT NULL)")
    op.create_index('uq_publications_un_brouillon', 'publications', ['statut'], unique=True,
                    postgresql_where=sa.text("statut = 'brouillon'"))

    op.create_table('travaux',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('type', sa.String(length=30), nullable=False),
        sa.Column('statut', sa.String(length=10), nullable=False),
        sa.Column('source', sa.String(length=10), nullable=False),
        sa.Column('etapes', postgresql.JSONB(astext_type=sa.Text()), server_default=sa.text("'[]'::jsonb"), nullable=False),
        sa.Column('cree_par', sa.Integer(), nullable=True),
        sa.Column('debut', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('fin', sa.DateTime(timezone=True), nullable=True),
        sa.Column('publication_id', sa.Integer(), nullable=True),
        sa.Column('dossier', sa.Text(), nullable=True),
        sa.CheckConstraint(_dans('type', ('preparation_publication',)), name='ck_travaux_type'),
        sa.CheckConstraint(_dans('statut', ('en_cours', 'termine', 'echec')), name='ck_travaux_statut'),
        sa.CheckConstraint(_dans('source', ('hdx', 'fichier')), name='ck_travaux_source'),
        sa.ForeignKeyConstraint(['cree_par'], ['comptes.id'], ondelete='SET NULL'),
        sa.ForeignKeyConstraint(['publication_id'], ['publications.id'], ondelete='SET NULL'),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index('uq_travaux_un_en_cours', 'travaux', ['type'], unique=True,
                    postgresql_where=sa.text("statut = 'en_cours'"))

    op.create_table('journal_audit',
        sa.Column('id', sa.BigInteger(), nullable=False),
        sa.Column('le', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('acteur_id', sa.Integer(), nullable=True),  # sans clé étrangère : l'identifiant survit au compte
        sa.Column('action', sa.String(length=40), nullable=False),
        sa.Column('cible', sa.String(length=100), nullable=True),
        sa.Column('details', postgresql.JSONB(astext_type=sa.Text()), server_default=sa.text("'{}'::jsonb"), nullable=False),
        sa.Column('ip', sa.String(length=45), nullable=True),
        sa.CheckConstraint(_dans('action', ACTIONS), name='ck_journal_audit_action'),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index('ix_journal_audit_le', 'journal_audit', ['le'])
    op.create_index('ix_journal_audit_action_le', 'journal_audit', ['action', 'le'])
    op.create_index('ix_journal_audit_acteur_id', 'journal_audit', ['acteur_id'])


def downgrade() -> None:
    op.drop_table('journal_audit')
    op.drop_table('travaux')
    op.execute("DELETE FROM publications WHERE statut <> 'publiee'")
    op.drop_index('uq_publications_un_brouillon', table_name='publications')
    op.drop_constraint('ck_publications_publiee_datee', 'publications', type_='check')
    op.drop_constraint('ck_publications_statut', 'publications', type_='check')
    op.drop_constraint('fk_publications_publiee_par', 'publications', type_='foreignkey')
    op.drop_constraint('fk_publications_auteur_id', 'publications', type_='foreignkey')
    op.alter_column('publications', 'publiee_le', existing_type=sa.DateTime(timezone=True),
                    existing_server_default=sa.text('now()'), nullable=False)
    for colonne in ('abandonnee_le', 'publiee_par', 'auteur_id', 'cree_le', 'statut'):
        op.drop_column('publications', colonne)
    op.drop_index('ix_tentatives_le', table_name='tentatives')
    op.drop_column('comptes', 'refuse_le')
    op.drop_column('comptes', 'motif_refus')
