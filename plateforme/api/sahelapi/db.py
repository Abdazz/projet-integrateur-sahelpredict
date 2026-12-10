"""Accès à la base PostgreSQL (SQLAlchemy)."""
from collections.abc import Iterator
from functools import lru_cache

from sqlalchemy import Engine, create_engine
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from .config import reglages


class Base(DeclarativeBase):
    """Base déclarative commune des modèles."""


@lru_cache
def moteur() -> Engine:
    return create_engine(reglages().database_url, pool_pre_ping=True)


def SessionLocal() -> Session:
    return sessionmaker(bind=moteur(), expire_on_commit=False)()


def session() -> Iterator[Session]:
    """Dépendance FastAPI : une session par requête."""
    with SessionLocal() as s:
        yield s
