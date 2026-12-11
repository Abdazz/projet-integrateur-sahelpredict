"""Fixtures communes : base de test PostgreSQL, client HTTP et session."""
import os
from pathlib import Path
from urllib.parse import urlsplit

import pytest

# L'URL de test doit être imposée avant tout import de l'application.
URL_TEST = os.environ.get(
    "SAHELPREDICT_DATABASE_URL_TEST",
    "postgresql+psycopg://sahelpredict:sahelpredict@localhost:5434/sahelpredict_test",
)


def base_de_test_valide(url: str) -> bool:
    """Vrai si le nom de la base finit par « _test » : les tests vident toutes les tables (TRUNCATE)."""
    nom = urlsplit(url).path.rsplit("/", 1)[-1]
    return nom.endswith("_test") and len(nom) > len("_test")


if not base_de_test_valide(URL_TEST):
    raise RuntimeError(
        f"Base de test refusée : son nom doit finir par « _test » (les tests vident toutes les tables) : « {urlsplit(URL_TEST).path.rsplit('/', 1)[-1]} »"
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
    """Client de test ; il envoie par défaut l'en-tête Origin attendu par le contrôle d'origine."""
    with TestClient(creer_app(), headers={"Origin": "http://localhost:3000"}) as c:
        yield c


@pytest.fixture
def bd():
    with db.SessionLocal() as s:
        yield s


def creer_compte_actif(bd, courriel, mot_de_passe="mot-de-passe-solide-1", role="utilisateur", **champs):
    """Crée (et valide en base) un compte actif ; ``role`` : « utilisateur » ou « administrateur »."""
    from sahelapi.modeles import Compte
    from sahelapi.securite import hacher, normaliser_courriel

    compte = Compte(
        courriel=normaliser_courriel(courriel), nom=champs.get("nom", "Ana Test"),
        organisation=champs.get("organisation", "ONG Test"), fonction=champs.get("fonction", "Analyste"),
        motif="test", hash_mdp=hacher(mot_de_passe), role=role, statut=champs.get("statut", "actif"),
    )
    bd.add(compte)
    bd.commit()
    return compte


def connecter(client, courriel, mot_de_passe="mot-de-passe-solide-1"):
    """Ouvre une session via l'API (le cookie reste dans le client) et renvoie la réponse."""
    return client.post(
        "/api/v1/auth/connexion", json={"courriel": courriel, "mot_de_passe": mot_de_passe}
    )


@pytest.fixture
def ip_client(client):
    """Permet de choisir l'adresse IP vue par l'API : ``ip_client["ip"] = "10.0.0.2"``."""
    from sahelapi import securite

    courante = {"ip": "10.0.0.1"}
    client.app.dependency_overrides[securite.adresse_ip] = lambda: courante["ip"]
    yield courante
    client.app.dependency_overrides.pop(securite.adresse_ip, None)


# --- Mailpit (serveur SMTP local de démonstration) ---

URL_MAILPIT = os.environ.get("SAHELPREDICT_URL_MAILPIT", "http://localhost:8025")


def vider_mailpit() -> None:
    """Supprime tous les courriels reçus par Mailpit (à appeler avant le test qui les lit)."""
    import httpx

    httpx.delete(f"{URL_MAILPIT}/api/v1/messages", timeout=5).raise_for_status()


def courriels_recus(destinataire: str, attendus: int = 1, delai: float = 5.0) -> list[dict]:
    """Attend (par sondages brefs) les courriels adressés à ``destinataire`` et renvoie leur contenu."""
    import time

    import httpx

    fin = time.monotonic() + delai
    trouves: list[dict] = []
    while True:
        liste = httpx.get(f"{URL_MAILPIT}/api/v1/messages", timeout=5).json()["messages"]
        trouves = [
            httpx.get(f"{URL_MAILPIT}/api/v1/message/{m['ID']}", timeout=5).json()
            for m in liste
            if any(a["Address"] == destinataire for a in m["To"])
        ]
        if len(trouves) >= attendus or time.monotonic() > fin:
            return trouves
        time.sleep(0.1)


# --- Aides pour les routes de réunion ---

def lire_csv_archive_j7(mois_origine: str):
    """Lit l'archive du modèle (351 lignes) et garde les lignes d'un mois d'origine."""
    import pandas as pd

    from sahelapi.config import reglages

    chemin = reglages().racine_depot / "reports/previsions_prospectives/previsions_j7_h3_2026-11_a_2027-01.csv"
    df = pd.read_csv(chemin)
    return df[df["mois_origine"] == mois_origine].reset_index(drop=True)


@pytest.fixture
def base_archives(bd):
    """Base chargée (prix, marchés) puis importée des archives de prévisions."""
    from taches import charger_donnees, importer_archives

    charger_donnees.charger(bd)
    importer_archives.importer(bd)
    return bd


@pytest.fixture
def client_connecte(client, bd):
    """Client dont la session est ouverte pour un compte actif de rôle utilisateur."""
    creer_compte_actif(bd, "analyste@example.org")
    assert connecter(client, "analyste@example.org").status_code == 200
    return client


def inserer_brouillon(bd, depuis_origine: str, valeur: float, nouvelle_origine: str):
    """Copie les prévisions de la publication « modele » publiée d'origine ``depuis_origine`` dans un
    brouillon (``statut="brouillon"``, ``publiee_le=None``) dont toutes les prévisions valent ``valeur``."""
    from sqlalchemy import select

    from sahelapi.modeles import Prevision, Publication

    source = bd.execute(
        select(Publication).where(Publication.methode == "modele", Publication.statut == "publiee",
                                  Publication.mois_origine == depuis_origine)
        .order_by(Publication.id).limit(1)
    ).scalar_one()
    brouillon = Publication(
        statut="brouillon", publiee_le=None, source="calcul", methode="modele",
        mois_origine=nouvelle_origine, version_modele=source.version_modele)
    bd.add(brouillon)
    bd.flush()
    for p in bd.execute(select(Prevision).where(Prevision.publication_id == source.id)).scalars().all():
        bd.add(Prevision(
            publication_id=brouillon.id, market_id=p.market_id, cereale=p.cereale, horizon=p.horizon,
            mois_cible=p.mois_cible, dernier_prix=p.dernier_prix, prevision=valeur,
            borne_basse=valeur, borne_haute=valeur, variation_prevue=p.variation_prevue,
            alerte=p.alerte, naive_corrigee=p.naive_corrigee, naive=p.naive))
    bd.commit()
    return brouillon


def brouillon_synthetique(bd, dossier: Path, valeur: float = 9999.0, rapport_niveau: str = "ok"):
    """Brouillon d'origine 2026-11 prêt à la relecture, sans sous-processus (base des archives chargée).

    Écrit dans ``dossier`` le CSV préparé = ``data/processed`` + 120 lignes 2026-11 (dernier prix × 1,02),
    crée le travail « termine » (rapport de qualité du niveau demandé) et le brouillon : h = 3, lignes de
    l'archive d'origine 2026-10 recopiées avec la cible 2027-02 ; h = 4, mêmes lignes avec la cible
    2027-03 ; toutes les prévisions (et leurs bornes) valent ``valeur``. Les 3 couples absents de l'archive
    sont complétés (référence = dernier prix) : la grille de l'aperçu est entière. ``empreinte_donnees`` :
    SHA-256 exact du CSV écrit.
    """
    import hashlib

    import pandas as pd
    from sqlalchemy import select

    from sahelapi.config import reglages
    from sahelapi.libelles import CONTROLES, NIVEAUX_CONTROLE
    from sahelapi.modeles import CEREALES, Marche, Prevision, Publication, Travail
    from taches import preparer_publication

    racine = reglages().racine_depot
    dossier = Path(dossier)
    dossier.mkdir(parents=True, exist_ok=True)
    df = pd.read_csv(racine / "data/processed/prix_cereales_mensuels.csv", dtype={"mois": str})
    nouveau = df[df["mois"] == "2026-10"].copy()
    nouveau["mois"] = "2026-11"
    for colonne in ("prix_brut", "prix", "prix_complete"):
        nouveau[colonne] = (nouveau[colonne] * 1.02).round(1)
    nouveau[["fige", "suspect", "interpole"]] = False
    chemin = dossier / preparer_publication.CSV_PREPARE
    pd.concat([df, nouveau], ignore_index=True).to_csv(chemin, index=False)
    derniers = {(int(r.market_id), r.cereale): float(r.prix) for r in nouveau.itertuples()}

    rapport = {"niveau": rapport_niveau, "controles": [{
        "code": "derive", "libelle": CONTROLES["derive"], "niveau": rapport_niveau,
        "message": f"Contrôle synthétique{chr(0xA0)}: {NIVEAUX_CONTROLE[rapport_niveau]}.", "details": []}]}
    etapes = preparer_publication.etapes_initiales()
    for e in etapes:
        if e["code"] in ("telechargement", "nettoyage", "controles", "calcul"):
            e["statut"] = "ok"
        if e["code"] == "controles":
            e["resultat"] = rapport
        if e["code"] == "relecture":
            e["statut"] = "en_cours"
    travail = Travail(type="preparation_publication", statut="termine", source="fichier", etapes=etapes,
                      dossier=str(dossier))
    archive = bd.execute(select(Publication).where(
        Publication.source == "archive", Publication.methode == "modele",
        Publication.mois_origine == "2026-10")).scalar_one()
    brouillon = Publication(
        statut="brouillon", publiee_le=None, source="calcul", methode="modele", mois_origine="2026-11",
        version_modele=archive.version_modele, empreinte_modele=archive.empreinte_modele,
        empreinte_donnees=hashlib.sha256(chemin.read_bytes()).hexdigest())
    bd.add(brouillon)
    bd.flush()
    copiees = {(p.market_id, p.cereale): p for p in bd.execute(
        select(Prevision).where(Prevision.publication_id == archive.id, Prevision.horizon == 3)).scalars()}
    for m in bd.execute(select(Marche.market_id)).scalars():
        for c in CEREALES:
            dernier = derniers[(m, c)]
            source = copiees.get((m, c))
            reference = source.naive_corrigee if source is not None else dernier
            for h, cible in ((3, "2027-02"), (4, "2027-03")):
                bd.add(Prevision(
                    publication_id=brouillon.id, market_id=m, cereale=c, horizon=h, mois_cible=cible,
                    dernier_prix=dernier, prevision=valeur, borne_basse=valeur, borne_haute=valeur,
                    variation_prevue=valeur / dernier - 1, alerte=valeur / dernier - 1 > 0.055,
                    naive_corrigee=reference, naive=dernier))
    travail.publication_id = brouillon.id
    bd.add(travail)
    bd.commit()
    return brouillon
