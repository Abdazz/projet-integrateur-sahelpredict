"""Socle du lot 2 : statut des publications, tables travaux et journal d'audit, lecteurs filtrés."""
import ast
import re
from datetime import UTC, datetime
from pathlib import Path

import pytest
from sqlalchemy import inspect
from sqlalchemy.exc import IntegrityError

from sahelapi.modeles import Publication
from tests.conftest import inserer_brouillon

RACINE_PLATEFORME = Path(__file__).resolve().parents[2]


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
    assert "9999" not in client_connecte.get("/api/v1/marches/129?mois_reunion=2026-11").text
    assert "9999" not in client_connecte.get("/api/v1/regions/synthese?mois_reunion=2026-11").text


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
