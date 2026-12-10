"""Fixtures communes : base de test PostgreSQL, client HTTP et session."""
import os
from pathlib import Path

import pytest

# L'URL de test doit être imposée avant tout import de l'application.
URL_TEST = os.environ.get(
    "SAHELPREDICT_DATABASE_URL_TEST",
    "postgresql+psycopg://sahelpredict:sahelpredict@localhost:5434/sahelpredict_test",
)
os.environ["SAHELPREDICT_DATABASE_URL"] = URL_TEST
os.environ.setdefault("SAHELPREDICT_COOKIE_SECURISE", "false")

from alembic import command  # noqa: E402
from alembic.config import Config  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from sqlalchemy import inspect, text  # noqa: E402

from sahelapi import db  # noqa: E402
from sahelapi.app import creer_app  # noqa: E402

RACINE_API = Path(__file__).resolve().parent.parent


@pytest.fixture(scope="session", autouse=True)
def _schema():
    """Applique les migrations une fois par session de tests."""
    cfg = Config(str(RACINE_API / "alembic.ini"))
    cfg.set_main_option("script_location", str(RACINE_API / "migrations"))
    command.upgrade(cfg, "head")
    yield


@pytest.fixture(autouse=True)
def _vider_tables():
    """Vide toutes les tables après chaque test (sans effet s'il n'y en a aucune)."""
    yield
    with db.moteur().begin() as cx:
        tables = [
            n for n in inspect(cx).get_table_names() if n != "alembic_version"
        ]
        if tables:
            noms = ", ".join(f'"{n}"' for n in tables)
            cx.execute(text(f"TRUNCATE {noms} RESTART IDENTITY CASCADE"))


@pytest.fixture
def client():
    with TestClient(creer_app()) as c:
        yield c


@pytest.fixture
def bd():
    with db.SessionLocal() as s:
        yield s
