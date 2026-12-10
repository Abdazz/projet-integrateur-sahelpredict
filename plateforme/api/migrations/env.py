"""Environnement Alembic : cible Base.metadata, URL issue des réglages."""
from alembic import context
from sqlalchemy import create_engine

from sahelapi.config import reglages
from sahelapi import modeles  # noqa: F401  (enregistre les tables)
from sahelapi.db import Base

cible = Base.metadata


def _url() -> str:
    return reglages().database_url


def migrer_hors_ligne() -> None:
    context.configure(url=_url(), target_metadata=cible, literal_binds=True)
    with context.begin_transaction():
        context.run_migrations()


def migrer_en_ligne() -> None:
    moteur = create_engine(_url())
    with moteur.connect() as cx:
        context.configure(connection=cx, target_metadata=cible)
        with context.begin_transaction():
            context.run_migrations()
    moteur.dispose()


if context.is_offline_mode():
    migrer_hors_ligne()
else:
    migrer_en_ligne()
