"""Tests du premier cycle de corrections de la tâche 10 : libellés, espaces insécables, notes, en-têtes HTTP."""
import io
import re

import pytest
from openpyxl import load_workbook

from sahelapi import affichage, libelles
from sahelapi.exports import contexte, pdf
from sahelapi.modeles import Marche, Selection
from sahelapi.schemas import LignePrevision, Qualite
from tests.test_exports import EX, SOURCE, _compte_id, _lignes, _selectionner, cellules, texte_pdf

NBSP = " "


def _ligne(variation, alerte=False):
    return LignePrevision(
        market_id=1, marche="M", region="R", cereale="mil", mois_origine="2026-10", mois_cible="2027-01",
        horizon=3, dernier_prix=200.0, prevision=210.0, borne_basse=None, borne_haute=None,
        variation_pct=variation, alerte=alerte, reference=None, libelle_reference="x", motif_absence=None,
        qualite=Qualite(figees_24m=0, manquants_24m=0, suspects_24m=0), selectionnee=False)


def _marche_dans(bd, region):
    return bd.query(Marche).filter(Marche.region == region).order_by(Marche.nom).first()


# --- 1. libellés d'affichage ---

def test_libelles():
    assert libelles.libelle_cereale("mais") == "maïs" and libelles.libelle_cereale("mil") == "mil"
    assert libelles.libelle_cereale("riz") == "riz"
    assert libelles.libelle_region("Boucle Du Mouhoun") == "Boucle du Mouhoun"
    assert libelles.libelle_region("Plateau-Central") == "Plateau-Central"
    assert libelles.CEREALES["mais"] == "maïs" and libelles.REGIONS == {"Boucle Du Mouhoun": "Boucle du Mouhoun"}


def test_api_expose_les_libelles(client_connecte, base_archives):
    r = client_connecte.get("/api/v1/reunions/2026-12").json()
    ligne = next(l for l in r["lignes"] if l["cereale"] == "mais" and l["region"] == "Boucle Du Mouhoun")
    assert ligne["cereale_libelle"] == "maïs" and ligne["region_libelle"] == "Boucle du Mouhoun"
    assert all("cereale_libelle" in l and "region_libelle" in l for l in r["lignes"])
    marches = client_connecte.get("/api/v1/marches").json()
    assert {m["region_libelle"] for m in marches if m["region"] == "Boucle Du Mouhoun"} == {"Boucle du Mouhoun"}
    mid = _marche_dans(base_archives, "Boucle Du Mouhoun").market_id
    fiche = client_connecte.get(f"/api/v1/marches/{mid}", params={"mois_reunion": "2026-12"}).json()
    assert fiche["region_libelle"] == "Boucle du Mouhoun"
    assert all(v["region_libelle"] for v in fiche["voisins"])
    assert {l["cereale_libelle"] for l in fiche["lignes"]} == {"mil", "sorgho", "maïs"}
    synthese = client_connecte.get("/api/v1/regions/synthese", params={"mois_reunion": "2026-12"}).json()
    assert {x["region_libelle"] for x in synthese if x["region"] == "Boucle Du Mouhoun"} == {"Boucle du Mouhoun"}


def test_exports_n_affichent_que_les_libelles(client_connecte, base_archives):
    _selectionner(base_archives, _compte_id(base_archives), ("Fara", "mais"))
    t = texte_pdf(client_connecte.get(f"{EX}/2026-12/note.pdf").content)
    assert "maïs" in t and "Boucle du Mouhoun" in t
    assert "Boucle Du" not in t and not re.search(r"\bmais\b", t)
    for nom in ("selection", "liste"):
        wb = load_workbook(io.BytesIO(client_connecte.get(f"{EX}/2026-12/{nom}.xlsx").content))
        valeurs = [c.value for ws in wb for ligne in ws.iter_rows() for c in ligne]
        assert "maïs" in valeurs and "Boucle du Mouhoun" in valeurs
        assert "mais" not in valeurs and "Boucle Du Mouhoun" not in valeurs


# --- 2. espaces insécables ---

def test_espaces_insecables_dans_les_textes_figes():
    source = "".join((pdf.GABARITS / nom).read_text(encoding="utf-8")
                     for nom in ("note.html", "liste.html", "methode.html"))
    assert f"80{NBSP}%" in source and f"2{NBSP}%" in source
    assert not re.search(r"\d [%]", source), "espace ordinaire avant %"
    from sahelapi.exports import excel
    assert f"Intervalle à 80{NBSP}% : borne basse (FCFA/kg)" in excel.ENTETES
    assert not any(re.search(r"\d [%]", h) for h in excel.ENTETES)


def test_texte_brut_du_pdf_garde_l_espace_insecable(client_connecte, base_archives):
    t = texte_pdf(client_connecte.get(f"{EX}/2026-12/note.pdf").content)
    assert f"80{NBSP}%" in t


# --- 3 et 6. direction : signe de la variation ---

@pytest.mark.parametrize("variation,alerte,attendu", [
    (5.0, False, "▲"), (-5.0, False, "▼"), (1.0, False, "●"), (-0.3, True, "●"), (2.0, False, "●"),
    (-2.0, False, "●"), (2.1, False, "▲"), (-0.3, False, "●"),
])
def test_fleche_suit_le_signe(variation, alerte, attendu):
    assert contexte.symbole(_ligne(variation, alerte)) == attendu


def test_alerte_ne_commande_que_la_couleur():
    assert contexte.sens(_ligne(-0.3, True)) == "alerte" and contexte.symbole(_ligne(-0.3, True)) == "●"


# --- 4. caractères de contrôle ---

@pytest.mark.parametrize("note", ["a\x0bb", "a\x00b", "a\rb", "a\x1fb"])
def test_note_avec_caractere_de_controle_refusee(client_connecte, base_archives, note):
    mid = _marche_dans(base_archives, "Boucle Du Mouhoun").market_id
    r = client_connecte.put(f"/api/v1/selections/2026-12/{mid}/mil", json={"note": note})
    assert r.status_code == 422


def test_note_avec_retour_a_la_ligne_et_tabulation_acceptee(client_connecte, base_archives):
    mid = _marche_dans(base_archives, "Boucle Du Mouhoun").market_id
    assert client_connecte.put(f"/api/v1/selections/2026-12/{mid}/mil", json={"note": "a\nb\tc"}).status_code == 200


def test_exports_avec_note_deja_corrompue(client_connecte, base_archives):
    _selectionner(base_archives, _compte_id(base_archives), ("Boromo", "mil"),
                  notes={("Boromo", "mil"): "avant\x0bapres\x1ffin"})
    assert client_connecte.get(f"{EX}/2026-12/note.pdf").status_code == 200
    r = client_connecte.get(f"{EX}/2026-12/selection.xlsx")
    assert r.status_code == 200
    assert "avantapresfin" in cellules(r.content)


# --- 6. mineurs ---

def test_grille_reunion_publique():
    assert callable(affichage.grille_reunion)


def test_ligne_sans_prevision_dans_selection_xlsx(client_connecte, base_archives):
    sans = next(l for l in _lignes(client_connecte) if l["prevision"] is None)
    _selectionner(base_archives, _compte_id(base_archives), (sans["marche"], sans["cereale"]))
    ws = load_workbook(io.BytesIO(client_connecte.get(f"{EX}/2026-12/selection.xlsx").content))["Sélection"]
    assert "pas de prévision" in [c.value for c in ws[2]]


def test_intitule_de_la_selection(client_connecte, base_archives):
    t = texte_pdf(client_connecte.get(f"{EX}/2026-12/note.pdf").content)
    assert "Marchés et céréales sélectionnés" in t


def test_mois_en_toutes_lettres_dans_excel(client_connecte, base_archives):
    wb = load_workbook(io.BytesIO(client_connecte.get(f"{EX}/2026-12/liste.xlsx").content))
    ws = wb["Liste"]
    entetes = [c.value for c in ws[1]]
    assert ws.cell(2, entetes.index("Mois cible") + 1).value == "janvier 2027"
    infos = {r[0].value: r[1].value for r in wb["Informations"].iter_rows()}
    assert infos["Dernier mois de prix utilisé"] == "octobre 2026"
    assert not re.search(r"\d{4}-\d{2}", cellules(client_connecte.get(f"{EX}/2026-12/liste.xlsx").content))


def test_format_numerique_des_variations(client_connecte, base_archives):
    ws = load_workbook(io.BytesIO(client_connecte.get(f"{EX}/2026-12/liste.xlsx").content))["Liste"]
    entetes = [c.value for c in ws[1]]
    col = entetes.index("Variation prévue (%)") + 1
    cellule = next(ws.cell(i, col) for i in range(2, 122) if ws.cell(i, col).value is not None)
    assert cellule.number_format == "+0.0;-0.0;0.0"


@pytest.mark.parametrize("nom", ["note.pdf", "selection.xlsx", "liste.xlsx"])
def test_exports_sans_cache(client_connecte, base_archives, nom):
    assert client_connecte.get(f"{EX}/2026-12/{nom}").headers["cache-control"] == "no-store"
