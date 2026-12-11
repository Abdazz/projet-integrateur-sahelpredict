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


def _config(sans=None, tmp_dir=None):
    env_file = EXEMPLE
    if sans:
        lignes = [l for l in EXEMPLE.read_text().splitlines() if not l.startswith(f"{sans}=")]
        env_file = tmp_dir / f"exemple_sans_{sans}.env"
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
def test_variables_obligatoires(variable, tmp_path):
    res = _config(sans=variable, tmp_dir=tmp_path)
    assert res.returncode != 0
    assert variable in res.stderr
    assert "manquante" in res.stderr  # message de la garde « :? », pas une autre erreur


def test_isolement_du_projet(config):
    assert config["name"] == "sahelpredict"
    assert config["volumes"]["pgdata"]["name"] == "sahelpredict_pgdata"
    assert config["volumes"]["travail"]["name"] == "sahelpredict_travail"
    assert config["networks"]["relais"]["name"] == "sahelpredict_relais"
    assert config["networks"]["default"]["name"] == "sahelpredict_default"


def test_caddy_attend_le_site_sain(config):
    assert config["services"]["caddy"]["depends_on"]["web"]["condition"] == "service_healthy"


def test_caddy_sans_volume_anonyme(config):
    """/data et /config de Caddy en mémoire (aucun certificat, aucune API d'administration) : aucun volume
    anonyme ne s'accumule à chaque recréation ni ne survit à un retour arrière."""
    caddy = config["services"]["caddy"]
    assert sorted(t.split(":")[0] for t in caddy["tmpfs"]) == ["/config", "/data"]
    assert [v["type"] for v in caddy["volumes"]] == ["bind"]
    texte = CADDYFILE.read_text()
    assert "auto_https off" in texte and "admin off" in texte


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


SCRIPTS = DOSSIER / "compose.sh"


def _lancer_compose_sh(script, env_extra, *args):
    env = {k: v for k, v in os.environ.items() if not k.startswith("SAHELPREDICT_")}
    env.update(env_extra)
    return subprocess.run(["bash", str(script), *args], capture_output=True, text=True, env=env)


def test_racine_obligatoire():
    res = _lancer_compose_sh(SCRIPTS, {}, "config")
    assert res.returncode != 0
    assert "SAHELPREDICT_RACINE manquante" in res.stderr


def test_projet_hors_sahelpredict_refuse(tmp_path):
    res = _lancer_compose_sh(SCRIPTS, {"SAHELPREDICT_RACINE": str(tmp_path), "SAHELPREDICT_PROJET": "autre"}, "ps")
    assert res.returncode == 1
    assert "SAHELPREDICT_PROJET" in res.stderr


def test_dossier_du_script_resolu_par_pwd_P(tmp_path):
    """Appelé par le lien « courante », compose.sh doit monter les fichiers du dossier de version réel."""
    version = tmp_path / "versions" / "abc1234" / "plateforme" / "deploiement"
    version.mkdir(parents=True)
    for nom in ("compose.sh", "docker-compose.prod.yml", "Caddyfile"):
        (version / nom).write_bytes((DOSSIER / nom).read_bytes())
    os.symlink(tmp_path / "versions" / "abc1234", tmp_path / "courante")
    racine = tmp_path / "racine"
    racine.mkdir()
    lignes = [l for l in EXEMPLE.read_text().splitlines() if not l.startswith("SAHELPREDICT_SECRETS=")]
    lignes.append(f"SAHELPREDICT_SECRETS={SECRETS}")
    (racine / "sahelpredict.env").write_text("\n".join(lignes) + "\n")
    script = tmp_path / "courante" / "plateforme" / "deploiement" / "compose.sh"
    res = _lancer_compose_sh(script, {"SAHELPREDICT_RACINE": str(racine)}, "config", "--format", "json")
    assert res.returncode == 0, res.stderr
    montage = json.loads(res.stdout)["services"]["caddy"]["volumes"][0]["source"]
    assert montage == str(tmp_path.resolve() / "versions" / "abc1234" / "plateforme" / "deploiement" / "Caddyfile")
    assert "courante" not in montage


def _fichiers_suivis():
    sortie = subprocess.run(["git", "ls-files", "-s", "--", str(DOSSIER)], capture_output=True, text=True,
                            cwd=DOSSIER, check=True).stdout
    return [(l.split()[0], l.split("\t")[1]) for l in sortie.splitlines()]


def test_scripts_executables_dans_git():
    scripts = [(mode, f) for mode, f in _fichiers_suivis() if f.endswith(".sh")]
    assert scripts
    for mode, f in scripts:
        assert mode == "100755", f"{f} : mode {mode} (git update-index --chmod=+x)"


def test_aucun_utilisateur_du_serveur_dans_les_fichiers_suivis():
    """Les valeurs interdites viennent de l'environnement de l'opérateur (jamais écrites dans le dépôt public)."""
    hote = os.environ.get("SAHELPREDICT_HOTE", "")
    if not hote:
        pytest.skip("SAHELPREDICT_HOTE non défini (utilisateur@hôte) : contrôle impossible sans les valeurs à interdire")
    utilisateur, _, machine = hote.rpartition("@")
    interdits = [machine]
    if utilisateur:
        interdits += [utilisateur + "@", "/home/" + utilisateur + "/"]
    for _, f in _fichiers_suivis():
        texte = (DOSSIER / f).read_text(errors="ignore")  # chemins relatifs à DOSSIER (git ls-files lancé depuis DOSSIER)
        for interdit in interdits:
            assert interdit not in texte, f
