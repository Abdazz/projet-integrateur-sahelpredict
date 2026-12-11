"""Tests du déploiement (preparer_racine.sh, deployer.sh, revenir.sh), répétés sur cette machine (--hote local).

Les tests marqués « lent » construisent les images et démarrent une pile de répétition distincte de la pile de
démonstration : projet « sahelpredict-repetition », réseau 172.30.42.0/24, port 8731 sur la boucle locale,
racine SAHELPREDICT_RACINE_REPETITION (défaut ~/.local/state/sahelpredict-repetition). Cette pile reste en place
après les tests (elle sert aux tâches suivantes). Aucun test ne touche un conteneur, une image ou un volume qui
n'appartient pas au projet de répétition, hormis les images sahelpredict-api et sahelpredict-web.
"""
import json
import os
import re
import socket
import subprocess
import sys
import tarfile
import time
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

import pytest

DOSSIER = Path(__file__).resolve().parent.parent
DEPOT = DOSSIER.parent.parent
PREPARER = DOSSIER / "preparer_racine.sh"
DEPLOYER = DOSSIER / "deployer.sh"
REVENIR = DOSSIER / "revenir.sh"

PROJET = "sahelpredict-repetition"
RESEAU = "172.30.42"
PORT = 8731
RACINE = Path(os.environ.get("SAHELPREDICT_RACINE_REPETITION",
                             str(Path.home() / ".local" / "state" / "sahelpredict-repetition")))
# Dernier commit de la tâche 4 (composition de production) et commit qui le précède sur la branche.
COMMIT_TACHE_4 = "6b255ef"
COMMIT_ANTERIEUR = "b7af7b2"
DUREE_MAX = 3600


def _commit(ref):
    return subprocess.run(["git", "rev-parse", f"{ref}^{{commit}}"], capture_output=True, text=True,
                          cwd=DEPOT, check=True).stdout.strip()[:12]


def _env(projet):
    env = {k: v for k, v in os.environ.items() if not k.startswith("SAHELPREDICT_")}
    env["SAHELPREDICT_PROJET"] = projet
    return env


def _lancer(script, *args, racine=RACINE, projet=PROJET, cible=True):
    options = ["--hote", "local", "--racine", str(racine)] if cible else []
    return subprocess.run(["bash", str(script), *options, *args], capture_output=True, text=True,
                          env=_env(projet), timeout=DUREE_MAX)


def _sortie(res):
    return res.stdout + res.stderr


def _regler(racine, **reglages):
    """Remplace (ou ajoute) des lignes NOM=valeur dans sahelpredict.env."""
    fichier = racine / "sahelpredict.env"
    lignes = fichier.read_text().splitlines()
    for nom, valeur in reglages.items():
        nouvelles = [f"{nom}={valeur}" if l.startswith(f"{nom}=") else l for l in lignes]
        if nouvelles == lignes and f"{nom}={valeur}" not in lignes:
            nouvelles.append(f"{nom}={valeur}")
        lignes = nouvelles
    fichier.write_text("\n".join(lignes) + "\n")


def _reglage(racine, nom):
    valeurs = [l.split("=", 1)[1] for l in (racine / "sahelpredict.env").read_text().splitlines()
               if l.startswith(f"{nom}=")]
    return valeurs[-1] if valeurs else None


def _images(depot_image):
    sortie = subprocess.run(["docker", "image", "ls", depot_image, "--format", "{{.Tag}} {{.ID}}"],
                            capture_output=True, text=True, check=True).stdout
    return dict(l.split() for l in sortie.splitlines() if l.strip())


def _conteneurs(projet, service=None, tous=False):
    commande = ["docker", "ps", "-q", "--filter", f"label=com.docker.compose.project={projet}"]
    if service:
        commande += ["--filter", f"label=com.docker.compose.service={service}"]
    if tous:
        commande.append("-a")
    return subprocess.run(commande, capture_output=True, text=True, check=True).stdout.split()


def _inspecter(conteneur):
    sortie = subprocess.run(["docker", "inspect", conteneur], capture_output=True, text=True, check=True).stdout
    return json.loads(sortie)[0]


def _get(chemin):
    with urllib.request.urlopen(f"http://127.0.0.1:{PORT}{chemin}", timeout=15) as r:
        return r.status, r.read().decode()


def _port_libre(prefere):
    for port in (prefere, 0):
        with socket.socket() as s:
            try:
                s.bind(("127.0.0.1", port))
            except OSError:
                continue
            return s.getsockname()[1]
    raise RuntimeError("aucun port libre")


def _preparer(racine, projet):
    res = _lancer(PREPARER, racine=racine, projet=projet)
    assert res.returncode == 0, _sortie(res)
    return res


# --- Tests rapides -------------------------------------------------------------------------------------------------

def test_archive_contenu(tmp_path):
    archive = tmp_path / "version.tar.gz"
    res = _lancer(DEPLOYER, "--archive-seulement", str(archive), "HEAD", cible=False)
    assert res.returncode == 0, _sortie(res)
    assert archive.stat().st_size < 30 * 1024 * 1024
    with tarfile.open(archive) as tar:
        membres = {m.name.rstrip("/"): m for m in tar.getmembers()}
    noms = set(membres)
    assert "plateforme/deploiement/docker-compose.prod.yml" in noms
    assert any(n.startswith("modeles/") for n in noms)
    assert any(n.startswith("data/processed/") for n in noms)
    for attendu in ("plateforme/api/Dockerfile", "plateforme/web/Dockerfile", "plateforme/taches/initialiser.py",
                    "src/predire.py", "requirements-prototype.txt", "plateforme/caddy/Caddyfile"):
        assert attendu in noms, attendu
    for interdit in ("data/raw", "notebooks", "plateforme/web/e2e", "plateforme/api/tests"):
        assert not any(n == interdit or n.startswith(interdit + "/") for n in noms), interdit
    assert not any("node_modules" in n.split("/") for n in noms)
    assert not any(Path(n).name == ".env" or Path(n).name.startswith(".env.") for n in noms)
    # Le bit d'exécution de compose.sh est conservé (archive Git, mode 100755).
    assert membres["plateforme/deploiement/compose.sh"].mode & 0o111


def test_a_blanc_ne_touche_rien(tmp_path):
    racine = tmp_path / "racine"
    projet = "sahelpredict-essai-a-blanc"
    images_avant = (_images("sahelpredict-api"), _images("sahelpredict-web"))
    res = _lancer(DEPLOYER, "--a-blanc", "HEAD", racine=racine, projet=projet)
    assert res.returncode == 0, _sortie(res)
    assert "blanc" in res.stdout
    assert _commit("HEAD") in res.stdout
    assert not racine.exists()  # ni versions/, ni sahelpredict.env, ni lien
    assert (_images("sahelpredict-api"), _images("sahelpredict-web")) == images_avant
    assert _conteneurs(projet, tous=True) == []


def test_preparer_racine(tmp_path):
    racine = tmp_path / "racine"
    res = _preparer(racine, "sahelpredict-essai-preparer")
    assert (racine / "secrets").stat().st_mode & 0o777 == 0o700
    assert (racine / "sauvegardes").stat().st_mode & 0o777 == 0o700
    for dossier in ("versions", "deploiement", "journaux"):
        assert (racine / dossier).is_dir(), dossier
    base = racine / "secrets" / "base.env"
    assert base.stat().st_mode & 0o777 == 0o600
    contenu = base.read_text()
    mdp = re.search(r"^POSTGRES_PASSWORD=([0-9a-f]{64})$", contenu, re.M).group(1)
    assert (f"SAHELPREDICT_DATABASE_URL=postgresql+psycopg://sahelpredict:{mdp}@db:5432/sahelpredict"
            in contenu.splitlines())
    assert mdp not in _sortie(res)
    # Réglages non secrets : copiés de l'exemple, dossier des secrets pointé sur la racine.
    assert _reglage(racine, "SAHELPREDICT_SECRETS") == str(racine / "secrets")
    assert (racine / "sahelpredict.env").stat().st_mode & 0o777 == 0o644
    assert _reglage(racine, "SAHELPREDICT_URL_PUBLIQUE").startswith("https://")

    # Seconde exécution : refus, rien n'est modifié (ni base.env, ni sahelpredict.env).
    _regler(racine, SAHELPREDICT_RESEAU="172.30.99")
    reglages_avant = (racine / "sahelpredict.env").read_bytes()
    res2 = _lancer(PREPARER, racine=racine, projet="sahelpredict-essai-preparer")
    assert res2.returncode == 1
    assert "base.env" in res2.stderr
    assert base.read_text() == contenu
    assert (racine / "sahelpredict.env").read_bytes() == reglages_avant
    assert mdp not in _sortie(res2)


def test_port_occupe_refuse(tmp_path, nettoyer_projet):
    racine = tmp_path / "racine"
    projet = "sahelpredict-essai-port"
    nettoyer_projet(projet)
    _preparer(racine, projet)
    # 8731 si libre ; sinon (pile de répétition en marche), un autre port libre.
    port = _port_libre(PORT)
    _regler(racine, SAHELPREDICT_RESEAU=RESEAU, SAHELPREDICT_PORT=str(port))
    serveur = subprocess.Popen([sys.executable, "-m", "http.server", "--bind", "127.0.0.1", str(port)],
                               stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, cwd=tmp_path)
    try:
        for _ in range(50):
            with socket.socket() as s:
                if s.connect_ex(("127.0.0.1", port)) == 0:
                    break
            time.sleep(0.1)
        images_avant = (_images("sahelpredict-api"), _images("sahelpredict-web"))
        res = _lancer(DEPLOYER, "HEAD", racine=racine, projet=projet)
    finally:
        serveur.terminate()
        serveur.wait(10)
    assert res.returncode == 1, _sortie(res)
    assert f"Port {port} déjà utilisé par un autre service." in res.stderr
    assert not [d for d in (racine / "versions").iterdir() if not d.name.startswith(".")]
    assert (_images("sahelpredict-api"), _images("sahelpredict-web")) == images_avant
    assert _conteneurs(projet, tous=True) == []
    assert _reglage(racine, "SAHELPREDICT_VERSION") == ""


@pytest.fixture
def nettoyer_projet():
    """Retire, après le test, ce qu'un projet d'essai aurait créé si le script allait trop loin (régression)."""
    projets = []
    yield projets.append
    for projet in projets:
        assert projet.startswith("sahelpredict-essai-")
        filtre = ["--filter", f"label=com.docker.compose.project={projet}"]
        for objet, lister in (("container", ["docker", "ps", "-aq"]), ("volume", ["docker", "volume", "ls", "-q"]),
                              ("network", ["docker", "network", "ls", "-q"])):
            ids = subprocess.run(lister + filtre, capture_output=True, text=True).stdout.split()
            if ids:
                commande = ["docker", objet, "rm"] + (["-f"] if objet == "container" else []) + ids
                subprocess.run(commande, capture_output=True)


def _racine_prete(tmp_path, projet):
    racine = tmp_path / "racine"
    _preparer(racine, projet)
    _regler(racine, SAHELPREDICT_RESEAU=RESEAU, SAHELPREDICT_PORT=str(_port_libre(PORT)))
    return racine


def test_citation_posix_comprise_par_sh():
    """La commande envoyée par ssh est citée à la manière POSIX : un shell de connexion dash la comprend."""
    texte = "set -e\nprintf '%s\\n' \"a b\" $HOME `x` \\\\ fin 'c'\"'\"d"
    res = subprocess.run(["bash", "-c", 'source "$1"; citer_posix "$2"', "_", str(DOSSIER / "commun.sh"), texte],
                         capture_output=True, text=True, check=True)
    relu = subprocess.run(["sh", "-c", f"printf %s {res.stdout}"], capture_output=True, text=True, check=True)
    assert relu.stdout == texte


def test_projet_de_repetition_refuse_sur_un_hote_distant(tmp_path):
    env = _env("sahelpredict-repetition")
    res = subprocess.run(["bash", str(DEPLOYER), "--hote", "operateur@hote.invalid", "--racine", str(tmp_path),
                          "--a-blanc"], capture_output=True, text=True, env=env)
    assert res.returncode == 1
    assert "seul le projet « sahelpredict »" in res.stderr


def test_dossier_secrets_en_700_exige(tmp_path, nettoyer_projet):
    projet = "sahelpredict-essai-secrets"
    nettoyer_projet(projet)
    racine = _racine_prete(tmp_path, projet)
    (racine / "secrets").chmod(0o755)
    res = _lancer(DEPLOYER, "HEAD", racine=racine, projet=projet)
    assert res.returncode == 1, _sortie(res)
    assert "secrets/ doit avoir les droits 700" in res.stderr
    assert not (racine / "verrou").exists()  # verrou libéré à la sortie
    assert _conteneurs(projet, tous=True) == []


def test_verrou_empeche_deux_executions(tmp_path, nettoyer_projet):
    projet = "sahelpredict-essai-verrou"
    nettoyer_projet(projet)
    racine = _racine_prete(tmp_path, projet)
    (racine / "verrou").mkdir()
    (racine / "verrou" / "qui").write_text("deployer.sh essai\n")
    for script, args in ((DEPLOYER, ["HEAD"]), (REVENIR, [])):
        res = _lancer(script, *args, racine=racine, projet=projet)
        assert res.returncode == 1, _sortie(res)
        assert "Un autre déploiement ou retour est en cours (deployer.sh essai)" in res.stderr
        assert (racine / "verrou" / "qui").exists()  # le verrou d'autrui n'est pas retiré
    assert not [d for d in (racine / "versions").iterdir() if not d.name.startswith(".")]


DOCKER_FACTICE = """#!/bin/bash
# docker factice : réponses fixes pour d_sante (aucun conteneur réel).
case "$1" in
    ps) for a in "$@"; do case "$a" in label=com.docker.compose.service=*) echo "id-${a##*=}" ;; esac; done ;;
    inspect)
        service="${!#}"; service="${service#id-}"
        case "$3" in
            *Health*) echo healthy ;;
            *Config.Image*) echo "sahelpredict-$service:abc123abc123" ;;
            *Networks*) echo "172.30.42.10" ;;
        esac ;;
    compose) cat "$(dirname "$0")/environnement" ;;
esac
"""
CURL_FACTICE = """#!/bin/bash
case " $* " in *" -w "*) echo 200 ;; *) echo '{"statut":"ok","base":"ok"}' ;; esac
"""


@pytest.mark.parametrize("environnement,attendu", [("production", 0), ("developpement", 1)])
def test_sante_exige_l_environnement_de_production(tmp_path, environnement, attendu):
    faux = tmp_path / "bin"
    faux.mkdir()
    for nom, texte in (("docker", DOCKER_FACTICE), ("curl", CURL_FACTICE)):
        (faux / nom).write_text(texte)
        (faux / nom).chmod(0o755)
    (faux / "environnement").write_text(environnement + "\n")
    racine = tmp_path / "racine"
    version = racine / "versions" / "abc123abc123" / "plateforme" / "deploiement"
    version.mkdir(parents=True)
    (version / "compose.sh").write_bytes((DOSSIER / "compose.sh").read_bytes())
    (racine / "sahelpredict.env").write_text(f"SAHELPREDICT_PORT=8731\nSAHELPREDICT_RESEAU={RESEAU}\n")
    env = _env("sahelpredict-essai-sante")
    env["PATH"] = f"{faux}:{env['PATH']}"
    res = subprocess.run(
        ["bash", "-c", 'source "$1"; hote=local; racine="$2"; distant_fn d_sante abc123abc123', "_",
         str(DOSSIER / "commun.sh"), str(racine)], capture_output=True, text=True, env=env)
    assert res.returncode == attendu, _sortie(res)
    if attendu:
        assert "SAHELPREDICT_ENVIRONNEMENT vaut « developpement »" in res.stderr


# --- Répétition complète (lente) -----------------------------------------------------------------------------------

@pytest.fixture(scope="module")
def racine_repetition():
    if not (RACINE / "secrets" / "base.env").exists():
        _preparer(RACINE, PROJET)
    _regler(RACINE, SAHELPREDICT_PORT=str(PORT), SAHELPREDICT_RESEAU=RESEAU)
    return RACINE


def _deployer(commit, attendu_ok=True):
    res = _lancer(DEPLOYER, commit)
    if attendu_ok:
        assert res.returncode == 0, _sortie(res)[-6000:]
    return res


def _sante_ok():
    statut, corps = _get("/api/v1/sante")
    assert statut == 200 and json.loads(corps)["statut"] == "ok"
    statut, _ = _get("/connexion")
    assert statut == 200


def _horodatage(sortie, motif):
    for ligne in sortie.splitlines():
        m = re.match(r"^\[(\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d)\.(\d+)Z\] (.*)$", ligne)
        if m and motif in m.group(3):
            return datetime.fromisoformat(f"{m.group(1)}.{m.group(2)[:6]}+00:00")
    raise AssertionError(f"ligne « {motif} » absente de la sortie du déploiement")


def _date_docker(valeur):
    m = re.match(r"^(\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d)(?:\.(\d+))?Z$", valeur)
    return datetime.fromisoformat(f"{m.group(1)}.{(m.group(2) or '0')[:6].ljust(6, '0')}+00:00")


def _alembic_current():
    api = _conteneurs(PROJET, "api")[0]
    return subprocess.run(["docker", "exec", api, "alembic", "current"], capture_output=True, text=True,
                          check=True).stdout


def _psql(requete):
    db = _conteneurs(PROJET, "db")[0]
    return subprocess.run(["docker", "exec", db, "psql", "-U", "sahelpredict", "-d", "sahelpredict", "-tAc",
                           requete], capture_output=True, text=True, check=True).stdout.strip()


@pytest.mark.lent
def test_deploiement_puis_retour(racine_repetition):
    c4, tete = _commit(COMMIT_TACHE_4), _commit("HEAD")
    assert c4 != tete, "commiter le travail avant la répétition (HEAD doit suivre le commit de la tâche 4)"
    _deployer(c4)
    assert _reglage(RACINE, "SAHELPREDICT_VERSION") == c4
    _sante_ok()

    res = _deployer("HEAD")
    assert _reglage(RACINE, "SAHELPREDICT_VERSION") == tete
    assert _reglage(RACINE, "SAHELPREDICT_VERSION_PRECEDENTE") == c4
    assert os.readlink(RACINE / "courante") == f"versions/{tete}"
    _sante_ok()

    # Base à la tête des migrations (0007_consentement_notifications ou plus récente).
    courant = _alembic_current()
    m = re.search(r"^(\d{4})\w* \(head\)$", courant, re.M)
    assert m and int(m.group(1)) >= 7, courant

    # L'API de la nouvelle image démarre après la fin de la migration.
    api = _inspecter(_conteneurs(PROJET, "api")[0])
    assert api["Config"]["Image"] == f"sahelpredict-api:{tete}"
    assert _date_docker(api["State"]["StartedAt"]) > _horodatage(res.stdout, "Migration terminée")
    assert "SAHELPREDICT_ENVIRONNEMENT=production" in api["Config"]["Env"]

    statut, corps = _get("/api/v1/configuration")
    configuration = json.loads(corps)
    assert configuration["demande_acces_ouverte"] is False
    assert configuration["courriels_actifs"] is False

    # Caddy : adresse fixe .10 sur le réseau relais, aucun volume (tmpfs pour /data et /config).
    caddy = _inspecter(_conteneurs(PROJET, "caddy")[0])
    assert caddy["NetworkSettings"]["Networks"][f"{PROJET}_relais"]["IPAddress"] == f"{RESEAU}.10"
    assert not [m for m in caddy["Mounts"] if m["Type"] == "volume"]
    assert set(caddy["HostConfig"]["Tmpfs"]) == {"/data", "/config"}

    # Retour : version de la tâche 4, sans construction (images déjà présentes, aucune nouvelle image).
    images_avant = (_images("sahelpredict-api"), _images("sahelpredict-web"))
    retour = _lancer(REVENIR)
    assert retour.returncode == 0, _sortie(retour)[-6000:]
    assert _reglage(RACINE, "SAHELPREDICT_VERSION") == c4
    assert os.readlink(RACINE / "courante") == f"versions/{c4}"
    assert (_images("sahelpredict-api"), _images("sahelpredict-web")) == images_avant
    assert "build" not in _sortie(retour).lower()
    assert _inspecter(_conteneurs(PROJET, "api")[0])["Config"]["Image"] == f"sahelpredict-api:{c4}"
    _sante_ok()


@pytest.mark.lent
def test_retour_refuse_si_la_base_est_plus_recente(racine_repetition):
    tete = _commit("HEAD")
    _deployer("HEAD")
    revision = _psql("SELECT version_num FROM alembic_version")
    try:
        _psql("UPDATE alembic_version SET version_num = '9999_migration_inconnue'")
        retour = _lancer(REVENIR)
    finally:
        _psql(f"UPDATE alembic_version SET version_num = '{revision}'")
    assert retour.returncode == 1, _sortie(retour)
    assert "--avec-restauration" in retour.stderr
    assert f"avant-deploiement-{tete}" in retour.stderr
    assert _reglage(RACINE, "SAHELPREDICT_VERSION") == tete  # rien n'a changé
    _sante_ok()


@pytest.mark.lent
def test_deploiement_echoue_proprement(racine_repetition):
    c4, tete = _commit(COMMIT_TACHE_4), _commit("HEAD")
    url = _reglage(RACINE, "SAHELPREDICT_URL_PUBLIQUE")
    _regler(RACINE, SAHELPREDICT_URL_PUBLIQUE="http://exemple.org")
    try:
        res = _deployer(c4, attendu_ok=False)
    finally:
        _regler(RACINE, SAHELPREDICT_URL_PUBLIQUE=url)
    sortie = _sortie(res)
    assert res.returncode == 1, sortie
    assert "Échec du contrôle de santé" in sortie
    assert "revenir.sh" in sortie
    # Message de l'API (réglages de production refusés) : il nomme la variable, jamais sa valeur.
    lignes = [l for l in sortie.splitlines() if "SAHELPREDICT_ORIGINE_WEB" in l]
    assert lignes
    assert not any("exemple.org" in l for l in lignes)
    # La version en service n'a pas été remplacée ; le retour remet la précédente.
    assert _inspecter(_conteneurs(PROJET, "api")[0])["Config"]["Image"] == f"sahelpredict-api:{tete}"
    _sante_ok()
    retour = _lancer(REVENIR)
    assert retour.returncode == 0, _sortie(retour)[-6000:]
    assert _reglage(RACINE, "SAHELPREDICT_VERSION") == tete
    _sante_ok()


def _sans_marque_saine(commit):
    (RACINE / "versions" / commit / ".sain").unlink(missing_ok=True)


@pytest.mark.lent
def test_precedente_reste_la_derniere_version_saine(racine_repetition):
    """P sain, X échoue, puis Y : la précédente de Y est P (jamais X) et les images de P restent."""
    anterieur, c4, tete = _commit(COMMIT_ANTERIEUR), _commit(COMMIT_TACHE_4), _commit("HEAD")
    _deployer(c4)  # P
    _sans_marque_saine(tete)  # X : version qui n'a jamais passé les contrôles
    url = _reglage(RACINE, "SAHELPREDICT_URL_PUBLIQUE")
    _regler(RACINE, SAHELPREDICT_URL_PUBLIQUE="http://exemple.org")
    try:
        echec = _deployer(tete, attendu_ok=False)
    finally:
        _regler(RACINE, SAHELPREDICT_URL_PUBLIQUE=url)
    assert echec.returncode == 1
    assert _reglage(RACINE, "SAHELPREDICT_VERSION") == tete
    _deployer(anterieur)  # Y, sans retour préalable
    assert _reglage(RACINE, "SAHELPREDICT_VERSION") == anterieur
    assert _reglage(RACINE, "SAHELPREDICT_VERSION_PRECEDENTE") == c4
    for image in ("sahelpredict-api", "sahelpredict-web"):
        assert c4 in _images(image), image
    retour = _lancer(REVENIR)
    assert retour.returncode == 0, _sortie(retour)[-6000:]
    assert _reglage(RACINE, "SAHELPREDICT_VERSION") == c4
    _sante_ok()


SAUVEGARDER_FACTICE = """#!/usr/bin/env bash
# sauvegarder.sh factice (la tâche 7 fournira le vrai) : note chaque appel et crée un fichier daté.
set -euo pipefail
printf '%s\\n' "$*" >> "$SAHELPREDICT_RACINE/sauvegardes/appels-factices.txt"
: > "$SAHELPREDICT_RACINE/sauvegardes/$(date -u +%Y%m%dT%H%M%S%N)-$2.dump"
"""


def _poser_factice(nom, texte):
    poses = []
    for dossier in (RACINE / "versions").iterdir():
        cible = dossier / "plateforme" / "deploiement"
        if not dossier.name.startswith(".") and cible.is_dir():
            (cible / nom).write_text(texte)
            poses.append(cible / nom)
    return poses


def _retirer_factices(nom):
    for dossier in (RACINE / "versions").iterdir():
        (dossier / "plateforme" / "deploiement" / nom).unlink(missing_ok=True)


@pytest.mark.lent
def test_sauvegarde_avant_deploiement_jamais_refaite(racine_repetition):
    anterieur, c4, tete = _commit(COMMIT_ANTERIEUR), _commit(COMMIT_TACHE_4), _commit("HEAD")
    _deployer(anterieur)  # version en service différente de tete et de c4
    sauvegardes = RACINE / "sauvegardes"
    appels = sauvegardes / "appels-factices.txt"
    for f in sauvegardes.glob("*avant-deploiement-*"):
        f.unlink()
    appels.unlink(missing_ok=True)
    assert _reglage(RACINE, "SAHELPREDICT_VERSION") == anterieur
    try:
        _poser_factice("sauvegarder.sh", SAUVEGARDER_FACTICE)
        _deployer(tete)  # première fois : sauvegarde de la base d'avant la migration
        assert appels.read_text().splitlines() == [f"--etiquette avant-deploiement-{tete}"]
        premiere = sorted(sauvegardes.glob(f"*avant-deploiement-{tete}*"))
        assert len(premiere) == 1
        _poser_factice("sauvegarder.sh", SAUVEGARDER_FACTICE)
        relance = _deployer(tete)  # relance du même commit : base déjà touchée par lui, aucune nouvelle sauvegarde
        assert "aucune nouvelle sauvegarde" in relance.stdout
        assert sorted(sauvegardes.glob(f"*avant-deploiement-{tete}*")) == premiere
        # Une sauvegarde de ce nom existe déjà (tentative antérieure) : elle est conservée.
        (sauvegardes / f"20260101T000000-avant-deploiement-{c4}.dump").write_text("")
        _deployer(c4)
        assert len(appels.read_text().splitlines()) == 1
        assert len(list(sauvegardes.glob(f"*avant-deploiement-{c4}*"))) == 1
    finally:
        _retirer_factices("sauvegarder.sh")
        for f in sauvegardes.glob("*avant-deploiement-*"):
            f.unlink()
        appels.unlink(missing_ok=True)
    _sante_ok()


RESTAURER_FACTICE = """#!/usr/bin/env bash
# restaurer.sh factice (la tâche 7 fournira le vrai) : échoue, après avoir éventuellement abîmé le schéma.
set -euo pipefail
if [[ -f "$SAHELPREDICT_RACINE/sauvegardes/abimer-le-schema" ]]; then
    db="$(docker ps -q --filter "label=com.docker.compose.project=$SAHELPREDICT_PROJET" \\
        --filter label=com.docker.compose.service=db)"
    docker exec "$db" psql -U sahelpredict -d sahelpredict -qc "UPDATE alembic_version SET version_num = '0001'"
fi
echo "pg_restore factice : fichier illisible" >&2
exit 1
"""


@pytest.mark.lent
def test_restauration_echouee_laisse_un_etat_connu(racine_repetition):
    c4, tete = _commit(COMMIT_TACHE_4), _commit("HEAD")
    _deployer(tete)
    _deployer(c4)  # en service : c4 ; précédente : tete
    assert _reglage(RACINE, "SAHELPREDICT_VERSION_PRECEDENTE") == tete
    sauvegarde = RACINE / "sauvegardes" / "essai-illisible.dump"
    marque = RACINE / "sauvegardes" / "abimer-le-schema"
    mdp = re.search(r"^POSTGRES_PASSWORD=(.+)$", (RACINE / "secrets" / "base.env").read_text(), re.M).group(1)
    revision = _psql("SELECT version_num FROM alembic_version")
    sauvegarde.write_text("")
    try:
        _poser_factice("restaurer.sh", RESTAURER_FACTICE)
        # 1. La base n'a pas été touchée : la version retirée redémarre, saine ; consignes affichées.
        res = _lancer(REVENIR, "--avec-restauration", str(sauvegarde))
        assert res.returncode == 1, _sortie(res)
        assert f"La restauration de {sauvegarde} a échoué" in res.stderr
        assert f"version {c4} redémarrée et saine" in res.stderr
        assert f"ls -l {RACINE}/sauvegardes" in res.stderr
        assert f"avant-deploiement-{c4}" in res.stderr
        assert "--avec-restauration" in res.stderr
        assert mdp not in _sortie(res)
        assert _reglage(RACINE, "SAHELPREDICT_VERSION") == c4
        assert _inspecter(_conteneurs(PROJET, "api")[0])["Config"]["Image"] == f"sahelpredict-api:{c4}"
        _sante_ok()
        # 2. La base n'est plus à la tête de c4 : api et web restent arrêtés.
        marque.write_text("")
        res = _lancer(REVENIR, "--avec-restauration", str(sauvegarde))
        assert res.returncode == 1, _sortie(res)
        assert "api et web restent arrêtés" in res.stderr
        assert f"ls -l {RACINE}/sauvegardes" in res.stderr
        assert mdp not in _sortie(res)
        assert _conteneurs(PROJET, "api") == [] and _conteneurs(PROJET, "web") == []
        assert _reglage(RACINE, "SAHELPREDICT_VERSION") == c4
    finally:
        marque.unlink(missing_ok=True)
        sauvegarde.unlink(missing_ok=True)
        _retirer_factices("restaurer.sh")
        _psql(f"UPDATE alembic_version SET version_num = '{revision}'")
    _deployer(c4)  # remise en service
    _sante_ok()


@pytest.mark.lent
def test_deux_versions_gardees(racine_repetition):
    anterieur, c4, tete = _commit(COMMIT_ANTERIEUR), _commit(COMMIT_TACHE_4), _commit("HEAD")
    ancien = RACINE / "versions" / "0123456789ab"
    ancien.mkdir(exist_ok=True)
    for marque in (".complet", ".deploiement", ".sain"):
        (ancien / marque).touch()
        os.utime(ancien / marque, (1, 1))
    for commit in (anterieur, c4, tete):
        _deployer(commit)
    versions = {d.name for d in (RACINE / "versions").iterdir() if not d.name.startswith(".")}
    assert versions == {anterieur, c4, tete}  # le dossier ancien a été supprimé
    for image in ("sahelpredict-api", "sahelpredict-web"):
        etiquettes = {e for e in _images(image) if re.fullmatch(r"[0-9a-f]{12}", e)}
        assert etiquettes == {c4, tete}, image
    _sante_ok()
    assert _reglage(RACINE, "SAHELPREDICT_VERSION") == tete
