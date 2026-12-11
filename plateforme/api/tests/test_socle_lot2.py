"""Socle du lot 2 : statut des publications, tables travaux et journal d'audit, lecteurs filtrés."""
import ast
import importlib.util
import re
from datetime import UTC, datetime
from pathlib import Path

import pytest
from sqlalchemy import create_engine, inspect, text
from sqlalchemy.exc import IntegrityError

from sahelapi.modeles import Publication
from tests.conftest import inserer_brouillon

RACINE_PLATEFORME = Path(__file__).resolve().parents[2]
RACINE_API = Path(__file__).resolve().parents[1]
MIGRATION_0003 = RACINE_API / "migrations/versions/0003_administration.py"
MIGRATION_0008 = RACINE_API / "migrations/versions/0008_comptes_sur_invitation.py"


def test_publications_existantes_publiees(bd, base_archives):
    pubs = bd.query(Publication).all()
    assert pubs and {p.statut for p in pubs} == {"publiee"}
    assert all(p.publiee_le is not None and p.cree_le is not None for p in pubs)


def test_brouillon_sans_date_de_publication(bd):
    bd.add(Publication(statut="brouillon", publiee_le=datetime.now(UTC), source="calcul",
                       methode="modele", mois_origine="2026-11"))
    with pytest.raises(IntegrityError):
        bd.commit()


def test_un_seul_brouillon(bd):
    for _ in range(2):
        bd.add(Publication(statut="brouillon", publiee_le=None, source="calcul", methode="modele",
                           mois_origine="2026-11"))
    with pytest.raises(IntegrityError):
        bd.commit()


def test_tables_du_lot2(bd):
    noms = set(inspect(bd.get_bind()).get_table_names())
    assert {"travaux", "journal_audit"} <= noms
    colonnes = {c["name"] for c in inspect(bd.get_bind()).get_columns("comptes")}
    assert {"motif_refus", "refuse_le"} <= colonnes
    index = {i["name"] for i in inspect(bd.get_bind()).get_indexes("tentatives")}
    assert "ix_tentatives_le" in index


def test_lecteurs_ignorent_les_brouillons(client_connecte, base_archives):
    avant = client_connecte.get("/api/v1/reunions").json()
    inserer_brouillon(base_archives, depuis_origine="2026-09", valeur=9999.0, nouvelle_origine="2026-09")
    r = client_connecte.get("/api/v1/reunions/2026-11").json()
    assert r["lignes"] and all(l["prevision"] != 9999.0 for l in r["lignes"])
    assert client_connecte.get("/api/v1/reunions").json() == avant
    for chemin in ("/api/v1/marches/129?mois_reunion=2026-11", "/api/v1/regions/synthese?mois_reunion=2026-11"):
        reponse = client_connecte.get(chemin)
        assert reponse.status_code == 200
        assert not _contient_valeur(reponse.json(), 9999.0), chemin


def _contient_valeur(noeud, valeur: float) -> bool:
    """Parcourt la structure JSON : vrai si un nombre vaut ``valeur`` (aucune recherche dans le texte brut)."""
    if isinstance(noeud, dict):
        return any(_contient_valeur(v, valeur) for v in noeud.values())
    if isinstance(noeud, list):
        return any(_contient_valeur(v, valeur) for v in noeud)
    return isinstance(noeud, (int, float)) and not isinstance(noeud, bool) and noeud == valeur


APPELS_D_ERREUR = {"HTTPException", "EntreeInvalide", "ErreurCompte", "ErreurSource"}
ESPACE_ORDINAIRE_AVANT_PONCTUATION = re.compile(r" [:;!?%]")


def _nom_appele(noeud: ast.Call) -> str | None:
    f = noeud.func
    return f.id if isinstance(f, ast.Name) else f.attr if isinstance(f, ast.Attribute) else None


def test_messages_d_erreur_typographie():
    fautes = []
    for dossier in ("api/sahelapi", "taches"):
        for fichier in sorted((RACINE_PLATEFORME / dossier).rglob("*.py")):
            arbre = ast.parse(fichier.read_text(encoding="utf-8"))
            for noeud in ast.walk(arbre):
                if isinstance(noeud, ast.Call) and _nom_appele(noeud) in APPELS_D_ERREUR:
                    for sous in ast.walk(noeud):
                        if (isinstance(sous, ast.Constant) and isinstance(sous.value, str)
                                and ESPACE_ORDINAIRE_AVANT_PONCTUATION.search(sous.value)):
                            fautes.append(f"{fichier.relative_to(RACINE_PLATEFORME)}:{sous.lineno}")
    assert not fautes, f"Espace ordinaire avant la ponctuation double : {sorted(set(fautes))}"


def _charger_migration(chemin=MIGRATION_0003):
    spec = importlib.util.spec_from_file_location(chemin.stem, chemin)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_actions_de_la_migration_egales_a_celles_du_modele():
    """Les 14 actions de la migration 0003, plus les 2 de la migration 0008 (mise en ligne), sont celles du
    modèle, dans le même ordre."""
    from sahelapi.modeles import ACTIONS_JOURNAL

    m0003, m0008 = _charger_migration(), _charger_migration(MIGRATION_0008)
    assert tuple(m0008.AVANT) == tuple(m0003.ACTIONS) and len(m0003.ACTIONS) == 14
    assert tuple(m0008.APRES) == tuple(ACTIONS_JOURNAL)
    assert len(ACTIONS_JOURNAL) == 16


def test_migration_0003_sur_base_peuplee_et_descente(monkeypatch):
    """0002 -> 0003 conserve et date les publications existantes ; 0003 -> 0002 retire brouillons et abandonnées."""
    from alembic import command
    from alembic.config import Config
    from sqlalchemy.engine import make_url

    from sahelapi import config
    from tests.conftest import URL_TEST, base_de_test_valide

    nom = "sahelpredict_migration_test"
    url = make_url(URL_TEST).set(database=nom)
    assert base_de_test_valide(url.render_as_string(hide_password=False))
    admin = create_engine(make_url(URL_TEST).set(database="postgres"), isolation_level="AUTOCOMMIT")
    with admin.connect() as cx:
        cx.execute(text(f'DROP DATABASE IF EXISTS "{nom}"'))
        cx.execute(text(f'CREATE DATABASE "{nom}"'))
    monkeypatch.setenv("SAHELPREDICT_DATABASE_URL", url.render_as_string(hide_password=False))
    config.reglages.cache_clear()
    moteur = create_engine(url)
    try:
        cfg = Config(str(RACINE_API / "alembic.ini"))
        cfg.set_main_option("script_location", str(RACINE_API / "migrations"))
        command.upgrade(cfg, "0002")
        with moteur.begin() as cx:
            cx.execute(text("INSERT INTO marches VALUES (1, 'Kaya', 'Centre-Nord', 13.0, -1.0)"))
            cx.execute(text(
                "INSERT INTO comptes (courriel, nom, organisation, fonction, motif, hash_mdp, role, statut)"
                " VALUES ('a@example.org', 'A', 'O', 'F', 'M', 'x', 'administrateur', 'actif')"))
            cx.execute(text(
                "INSERT INTO publications (id, publiee_le, source, methode, mois_origine)"
                " VALUES (1, '2026-09-10 08:00+00', 'archive', 'modele', '2026-08')"))
            cx.execute(text(
                "INSERT INTO previsions (publication_id, market_id, cereale, horizon, mois_cible,"
                " dernier_prix, prevision, naive) VALUES (1, 1, 'mil', 3, '2026-11', 250, 260, 250)"))

        command.upgrade(cfg, "0003")
        with moteur.begin() as cx:
            ligne = cx.execute(text("SELECT statut, cree_le = publiee_le, publiee_le IS NOT NULL FROM publications WHERE id = 1")).one()
            assert tuple(ligne) == ("publiee", True, True)
            cx.execute(text(
                "INSERT INTO publications (id, statut, publiee_le, auteur_id, source, methode, mois_origine)"
                " VALUES (2, 'brouillon', NULL, 1, 'calcul', 'modele', '2026-09')"))
            cx.execute(text(
                "INSERT INTO previsions (publication_id, market_id, cereale, horizon, mois_cible,"
                " dernier_prix, prevision, naive) VALUES (2, 1, 'mil', 3, '2026-12', 250, 270, 250)"))

        command.downgrade(cfg, "0002")
        with moteur.begin() as cx:
            assert [r[0] for r in cx.execute(text("SELECT id FROM publications ORDER BY id"))] == [1]
            assert [r[0] for r in cx.execute(text("SELECT publication_id FROM previsions"))] == [1]
            colonnes = {c["name"] for c in inspect(cx).get_columns("publications")}
            assert "statut" not in colonnes and "cree_le" not in colonnes
            assert not {"travaux", "journal_audit"} & set(inspect(cx).get_table_names())
            assert cx.execute(text("SELECT publiee_le IS NOT NULL FROM publications WHERE id = 1")).scalar()
    finally:
        moteur.dispose()
        config.reglages.cache_clear()
        with admin.connect() as cx:
            cx.execute(text(f'DROP DATABASE IF EXISTS "{nom}" WITH (FORCE)'))
        admin.dispose()


def test_migration_0004_montee_et_descente(monkeypatch):
    """0003 -> 0004 crée revisions_prix (avec son index) ; 0004 -> 0003 la supprime."""
    from alembic import command
    from alembic.config import Config
    from sqlalchemy.engine import make_url

    from sahelapi import config
    from tests.conftest import URL_TEST, base_de_test_valide

    nom = "sahelpredict_migration_test"
    url = make_url(URL_TEST).set(database=nom)
    assert base_de_test_valide(url.render_as_string(hide_password=False))
    admin = create_engine(make_url(URL_TEST).set(database="postgres"), isolation_level="AUTOCOMMIT")
    with admin.connect() as cx:
        cx.execute(text(f'DROP DATABASE IF EXISTS "{nom}"'))
        cx.execute(text(f'CREATE DATABASE "{nom}"'))
    monkeypatch.setenv("SAHELPREDICT_DATABASE_URL", url.render_as_string(hide_password=False))
    config.reglages.cache_clear()
    moteur = create_engine(url)
    try:
        cfg = Config(str(RACINE_API / "alembic.ini"))
        cfg.set_main_option("script_location", str(RACINE_API / "migrations"))
        command.upgrade(cfg, "0004")
        with moteur.begin() as cx:
            assert "revisions_prix" in inspect(cx).get_table_names()
            assert {i["name"] for i in inspect(cx).get_indexes("revisions_prix")} == {"ix_revisions_prix_cle"}
        command.downgrade(cfg, "0003")
        with moteur.begin() as cx:
            assert "revisions_prix" not in inspect(cx).get_table_names()
    finally:
        moteur.dispose()
        config.reglages.cache_clear()
        with admin.connect() as cx:
            cx.execute(text(f'DROP DATABASE IF EXISTS "{nom}" WITH (FORCE)'))
        admin.dispose()
