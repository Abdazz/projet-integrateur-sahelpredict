def test_sante(client):
    r = client.get("/api/v1/sante")
    assert r.status_code == 200
    assert r.json() == {"statut": "ok", "base": "ok", "version_modele": "1.0"}


def test_alembic_cli():
    """La commande alembic fonctionne depuis plateforme/api (hors pytest)."""
    import os
    import subprocess
    import sys
    from pathlib import Path

    from tests.conftest import URL_TEST

    racine = Path(__file__).resolve().parent.parent
    r = subprocess.run(
        [sys.executable, "-m", "alembic", "current"],
        cwd=racine,
        env={**os.environ, "SAHELPREDICT_DATABASE_URL": URL_TEST},
        capture_output=True,
        text=True,
    )
    assert r.returncode == 0, r.stderr
