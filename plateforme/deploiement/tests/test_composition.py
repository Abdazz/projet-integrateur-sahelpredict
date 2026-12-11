"""Tests de la composition et du Caddyfile de production (aucun conteneur démarré)."""
import json
import os
import re
import subprocess
from pathlib import Path

import pytest

DOSSIER = Path(__file__).resolve().parent.parent
COMPOSE = DOSSIER / "docker-compose.prod.yml"
EXEMPLE = DOSSIER / "tests" / "exemple.env"
SECRETS = DOSSIER / "tests" / "secrets"
CADDYFILE = DOSSIER / "Caddyfile"
CADDYFILE_DEMO = DOSSIER.parent / "caddy" / "Caddyfile"
IMAGE_CADDY = "caddy:2.11.1-alpine"


def _env(**changements):
    # Les variables du processus l'emportent sur --env-file : on y fixe le dossier des secrets (absolu).
    env = {k: v for k, v in os.environ.items() if not k.startswith("SAHELPREDICT_")}
    env["SAHELPREDICT_SECRETS"] = str(SECRETS)
    env.update(changements)
    return env


def _config(sans=None):
    env_file = EXEMPLE
    if sans:
        lignes = [l for l in EXEMPLE.read_text().splitlines() if not l.startswith(f"{sans}=")]
        env_file = Path(os.environ.get("TMPDIR", "/tmp")) / f"exemple_sans_{sans}.env"
        env_file.write_text("\n".join(lignes) + "\n")
    env = _env()
    if sans:
        env.pop(sans, None)
    return subprocess.run(
        ["docker", "compose", "-f", str(COMPOSE), "--env-file", str(env_file), "config", "--format", "json"],
        capture_output=True, text=True, env=env, cwd=DOSSIER,
    )


@pytest.fixture(scope="module")
def config():
    res = _config()
    assert res.returncode == 0, res.stderr
    return json.loads(res.stdout)


def test_services_attendus(config):
    assert set(config["services"]) == {"db", "api", "web", "caddy"}


def test_seul_caddy_publie_un_port(config):
    for nom, service in config["services"].items():
        if nom != "caddy":
            assert not service.get("ports"), nom
    ports = config["services"]["caddy"]["ports"]
    assert len(ports) == 1
    assert ports[0]["host_ip"] == "127.0.0.1"
    assert str(ports[0]["published"]) == "8731"
    assert ports[0]["target"] == 3000


def test_reglages_production(config):
    api = config["services"]["api"]
    env = api["environment"]
    assert env["SAHELPREDICT_ENVIRONNEMENT"] == "production"
    assert env["SAHELPREDICT_COOKIE_SECURISE"] == "true"
    assert env["SAHELPREDICT_ORIGINE_WEB"] == "https://sahelpredict.example.org"
    assert env["SAHELPREDICT_URL_WEB"] == "https://sahelpredict.example.org"
    assert env["SAHELPREDICT_DEMANDE_ACCES_OUVERTE"] == "false"
    assert env["SAHELPREDICT_DATABASE_URL"].startswith("postgresql+psycopg://")  # issue de base.env
    assert api["image"] == "sahelpredict-api:abc1234"
    assert api["build"]["args"]["SAHELPREDICT_COMMIT"] == "abc1234"
    assert config["services"]["web"]["image"] == "sahelpredict-web:abc1234"
    web = config["services"]["web"]["environment"]
    assert web["SAHELPREDICT_API_INTERNE"] == "http://api:8000"
    assert web["SAHELPREDICT_ORIGINE_WEB"] == "https://sahelpredict.example.org"
    db = config["services"]["db"]
    assert db["environment"]["POSTGRES_USER"] == "sahelpredict"
    assert db["environment"]["POSTGRES_DB"] == "sahelpredict"
    assert db["image"] == "postgres:17-alpine"
    assert not any("initdb" in str(v) for v in db.get("volumes", []))


def test_aucun_reglage_smtp_dans_la_composition_et_smtp_facultatif():
    texte = COMPOSE.read_text()
    assert "SAHELPREDICT_SMTP" not in texte
    assert "mailpit" not in texte.lower()
    assert not (SECRETS / "smtp.env").exists()  # la configuration s'est résolue sans smtp.env
    assert re.search(r"smtp\.env\s*\n\s*required: false", texte)


def test_journaux_bornes(config):
    for nom, service in config["services"].items():
        log = service["logging"]
        assert log["driver"] == "json-file", nom
        assert log["options"]["max-size"] == "10m", nom
        assert str(log["options"]["max-file"]) == "3", nom


def test_ressources(config):
    limites = {"api": 2 * 1024**3, "web": 512 * 1024**2, "db": 1024**3, "caddy": 128 * 1024**2}
    for nom, service in config["services"].items():
        assert service["restart"] == "unless-stopped", nom
        assert int(service["mem_limit"]) == limites[nom], nom


def test_reseau_relais(config):
    ipam = config["networks"]["relais"]["ipam"]["config"][0]
    assert ipam["subnet"] == "172.30.42.0/24"
    assert ipam["ip_range"] == "172.30.42.128/25"
    assert ipam["gateway"] == "172.30.42.1"
    caddy = config["services"]["caddy"]
    assert caddy["networks"]["relais"]["ipv4_address"] == "172.30.42.10"
    assert caddy["environment"]["SAHELPREDICT_PASSERELLE"] == "172.30.42.1"
    assert "--forwarded-allow-ips=172.30.42.10" in config["services"]["api"]["command"]
    assert "--proxy-headers" in config["services"]["api"]["command"]


@pytest.mark.parametrize("variable", ["SAHELPREDICT_VERSION", "SAHELPREDICT_RESEAU",
                                      "SAHELPREDICT_URL_PUBLIQUE", "SAHELPREDICT_SECRETS"])
def test_variables_obligatoires(variable):
    res = _config(sans=variable)
    assert res.returncode != 0
    assert variable in res.stderr


def test_caddyfile_valide():
    res = subprocess.run(
        ["docker", "run", "--rm", "-e", "SAHELPREDICT_PASSERELLE=172.30.42.1",
         "-v", f"{CADDYFILE}:/etc/caddy/Caddyfile:ro", IMAGE_CADDY,
         "caddy", "validate", "--config", "/etc/caddy/Caddyfile", "--adapter", "caddyfile"],
        capture_output=True, text=True,
    )
    assert res.returncode == 0, res.stderr


def _bloc_header(chemin):
    texte = chemin.read_text()
    m = re.search(r"^\theader \{\n(.*?)^\t\}", texte, re.S | re.M)
    assert m, chemin
    return [l.strip() for l in m.group(1).splitlines() if l.strip() and not l.strip().startswith("#")]


def test_entetes_alignes_sur_la_demo():
    demo = _bloc_header(CADDYFILE_DEMO)
    prod = _bloc_header(CADDYFILE)
    assert demo
    for ligne in demo:
        assert ligne in prod, ligne
    assert 'Strict-Transport-Security "max-age=31536000"' in prod
    assert not any("includeSubDomains" in l or "preload" in l for l in prod)
    # Même limite de dépôt que la démonstration, aucun journal d'accès.
    assert "max_size 51MiB" in CADDYFILE.read_text() and "max_size 51MiB" in CADDYFILE_DEMO.read_text()
    assert not re.search(r"^\s*log\b", CADDYFILE.read_text(), re.M)
    assert CADDYFILE.read_text().count("header_up X-Forwarded-For {client_ip}") == 2
