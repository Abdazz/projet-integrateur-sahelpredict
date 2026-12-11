"""Tests des exports CSV (liste et sélection) et de la liste en PDF : mêmes colonnes et valeurs que les classeurs."""
import csv
import io
import re

import pytest
from openpyxl import load_workbook
from pypdf import PdfReader

from sahelapi.exports import excel
from tests.test_exports import (
    AVERTISSEMENT, EX, PDF_MIME, SOURCE, _compte_id, _lignes, _prix_en_demi, _selectionner, texte_pdf,
)

CSV_MIME = "text/csv; charset=utf-8"
BOM = b"\xef\xbb\xbf"
NBSP = " "


def lire_csv(contenu: bytes) -> list[list[str]]:
    """Lit un CSV « Excel en français » : BOM, séparateur « ; », fins de ligne CRLF."""
    assert contenu.startswith(BOM)
    texte = contenu[len(BOM):].decode("utf-8")
    assert texte.endswith("\r\n")
    return list(csv.reader(io.StringIO(texte, newline=""), delimiter=";"))


def donnees(lignes: list[list[str]]) -> list[list[str]]:
    """Lignes de données : ni l'en-tête, ni la ligne « Source » finale."""
    assert lignes[-1] == [SOURCE]
    return lignes[1:-1]


def feuille(client, nom: str, titre: str):
    return load_workbook(io.BytesIO(client.get(f"{EX}/2026-12/{nom}.xlsx").content))[titre]


def en_float(texte: str) -> float:
    assert "." not in texte and NBSP not in texte and " " not in texte, texte
    return float(texte.replace(",", "."))


def normaliser(texte: str) -> str:
    return " ".join(texte.split())


# --- liste.csv ---

def test_liste_csv_entete_http_et_format(client_connecte, base_archives):
    r = client_connecte.get(f"{EX}/2026-12/liste.csv")
    assert r.status_code == 200 and r.headers["content-type"] == CSV_MIME
    assert r.headers["content-disposition"] == 'attachment; filename="SahelPredict_liste_2026-12.csv"'
    assert r.headers["cache-control"] == "no-store"
    lignes = lire_csv(r.content)
    assert lignes[0] == list(excel.ENTETES)
    assert len(donnees(lignes)) == len(_lignes(client_connecte)) == 120
    assert all(len(l) == len(excel.ENTETES) for l in donnees(lignes))


def test_liste_csv_memes_valeurs_que_l_excel(client_connecte, base_archives):
    _prix_en_demi(base_archives)
    lignes = donnees(lire_csv(client_connecte.get(f"{EX}/2026-12/liste.csv").content))
    ws = feuille(client_connecte, "liste", "Liste")
    entetes = [c.value for c in ws[1]]
    classeur = [l for l in ws.iter_rows(min_row=2, values_only=True) if not str(l[0]).startswith("Source")]
    assert len(classeur) == len(lignes)
    for ligne_csv, ligne_x in zip(lignes, classeur):
        for nom, texte, valeur in zip(entetes, ligne_csv, ligne_x):
            if valeur is None:
                assert texte == "", nom
            elif nom in excel.NUMERIQUES:
                assert en_float(texte) == pytest.approx(valeur), (nom, texte, valeur)
            else:
                assert texte == valeur, nom
    boromo = next(l for l in lignes if l[0] == "Boromo" and l[2] == "maïs")
    assert boromo[entetes.index("Dernier prix (FCFA/kg)")] == "312,5"
    assert boromo[entetes.index("Prévision (FCFA/kg)")] == "340,5"
    assert boromo[entetes.index(f"Intervalle à 80{NBSP}% : borne basse (FCFA/kg)")] == "300,5"


def test_liste_csv_nombres_negatifs_non_neutralises(client_connecte, base_archives):
    lignes = donnees(lire_csv(client_connecte.get(f"{EX}/2026-12/liste.csv").content))
    i = list(excel.ENTETES).index("Variation prévue (%)")
    variations = [l[i] for l in lignes if l[i]]
    assert variations and all("," in v and not v.startswith("'") for v in variations)
    assert any(v.startswith("-") for v in variations)  # une baisse reste un nombre lisible par Excel


def test_liste_csv_donnees_trop_anciennes(client_connecte, base_archives):
    r = client_connecte.get(f"{EX}/2027-06/liste.csv")
    assert r.status_code == 200
    lignes = lire_csv(r.content)
    assert lignes[0] == list(excel.ENTETES)
    assert lignes[1] == ["Aucune prévision n'est affichée pour cette réunion : les derniers prix publiés datent de trop longtemps."]
    assert lignes[2:] == [[SOURCE]]


# --- selection.csv ---

def test_selection_csv_et_notes(client_connecte, base_archives):
    _selectionner(base_archives, _compte_id(base_archives), ("Boromo", "mil"), ("Boromo", "mais"),
                  notes={("Boromo", "mil"): "à surveiller ; voir\nle marché"})
    r = client_connecte.get(f"{EX}/2026-12/selection.csv")
    assert r.status_code == 200 and r.headers["content-type"] == CSV_MIME
    assert r.headers["content-disposition"] == 'attachment; filename="SahelPredict_selection_2026-12.csv"'
    assert r.headers["cache-control"] == "no-store"
    lignes = lire_csv(r.content)
    assert lignes[0] == list(excel.ENTETES) + ["Note"]
    corps = donnees(lignes)
    assert [l[0] for l in corps] == ["Boromo", "Boromo"]
    assert "à surveiller ; voir\nle marché" in [l[-1] for l in corps]   # point-virgule et retour à la ligne cités
    assert b'"\xc3\xa0 surveiller ; voir\nle march\xc3\xa9"' in r.content


def test_selection_csv_memes_valeurs_que_l_excel(client_connecte, base_archives):
    _prix_en_demi(base_archives)
    _selectionner(base_archives, _compte_id(base_archives), ("Boromo", "mais"), ("Boromo", "sorgho"))
    corps = donnees(lire_csv(client_connecte.get(f"{EX}/2026-12/selection.csv").content))
    ws = feuille(client_connecte, "selection", "Sélection")
    entetes = [c.value for c in ws[1]]
    classeur = [l for l in ws.iter_rows(min_row=2, values_only=True) if l[0] == "Boromo"]
    assert len(corps) == len(classeur) == 2
    for ligne_csv, ligne_x in zip(corps, classeur):
        for nom, texte, valeur in zip(entetes, ligne_csv, ligne_x):
            if valeur in (None, ""):
                assert texte == "", nom
            elif nom in excel.NUMERIQUES:
                assert en_float(texte) == pytest.approx(valeur), nom
            else:
                assert texte == valeur, nom


@pytest.mark.parametrize("note", ["=HYPERLINK(\"http://x\",\"a\")", "+1+1", "-2+3", "@SUM(1)", "\t=1+1",
                                  "\r=1+1"])
def test_selection_csv_neutralise_les_formules(client_connecte, base_archives, note):
    _selectionner(base_archives, _compte_id(base_archives), ("Boromo", "mil"), notes={("Boromo", "mil"): note})
    corps = donnees(lire_csv(client_connecte.get(f"{EX}/2026-12/selection.csv").content))
    attendue = note.replace("\r", "")  # caractère de contrôle retiré, comme dans le classeur
    assert corps[0][-1] == "'" + attendue


def test_selection_csv_vide(client_connecte, base_archives):
    r = client_connecte.get(f"{EX}/2026-12/selection.csv")
    assert r.status_code == 200
    lignes = lire_csv(r.content)
    assert lignes[0] == list(excel.ENTETES) + ["Note"]
    assert lignes[1:] == [["Aucun marché sélectionné pour cette réunion"], [SOURCE]]


def test_selection_csv_personnelle(client_connecte, base_archives, bd):
    from tests.conftest import creer_compte_actif
    autre = creer_compte_actif(bd, "autre@example.org")
    _selectionner(bd, autre.id, ("Boromo", "mil"))
    lignes = lire_csv(client_connecte.get(f"{EX}/2026-12/selection.csv").content)
    assert lignes[1] == ["Aucun marché sélectionné pour cette réunion"]


# --- liste.pdf ---

def test_liste_pdf(client_connecte, base_archives):
    _prix_en_demi(base_archives)
    r = client_connecte.get(f"{EX}/2026-12/liste.pdf")
    assert r.status_code == 200 and r.headers["content-type"] == PDF_MIME
    assert r.headers["content-disposition"] == 'attachment; filename="SahelPredict_liste_2026-12.pdf"'
    assert r.headers["cache-control"] == "no-store"
    assert r.content.startswith(b"%PDF")
    lecteur = PdfReader(io.BytesIO(r.content))
    assert len(lecteur.pages) >= 2
    assert all(p.mediabox.width > p.mediabox.height for p in lecteur.pages)  # A4 paysage
    t = texte_pdf(r.content)
    reunion = client_connecte.get("/api/v1/reunions/2026-12").json()
    for attendu in ("Liste des prévisions", "décembre 2026", "janvier 2027", "octobre 2026", "3 mois",
                    "Boromo", "maïs", "Boucle du Mouhoun", f"Intervalle à 80{NBSP}%", "FCFA/kg", "pas de prévision",
                    AVERTISSEMENT, SOURCE, "Page 1 sur", "120 prévisions"):
        assert attendu in t, attendu
    assert normaliser(reunion["etat"]["message"]) in normaliser(t)   # bandeau : la phrase de l'écran
    # Ligne de Boromo, maïs : arrondi du site (demi vers l'extérieur), jamais l'arrondi bancaire.
    boromo = re.search(r"Boromo Boucle du Mouhoun maïs (\S+) (\S+) (\S+ à \S+)", normaliser(t))
    assert boromo and boromo.groups() == ("313", "341", "301 à 381"), boromo and boromo.groups()
    for nom in {l["marche"] for l in reunion["lignes"]}:
        assert nom in t, nom
    assert "Boucle Du" not in t


def test_liste_pdf_donnees_trop_anciennes(client_connecte, base_archives):
    r = client_connecte.get(f"{EX}/2027-06/liste.pdf")
    assert r.status_code == 200 and r.content.startswith(b"%PDF")
    t = texte_pdf(r.content)
    assert "Liste des prévisions" in t
    assert "Aucune prévision n'est affichée pour cette réunion" in t
    assert "Les derniers prix publiés datent de trop longtemps" in t


# --- règles communes ---

@pytest.mark.parametrize("nom", ["liste.csv", "selection.csv", "liste.pdf"])
def test_nouveaux_exports_exigent_une_session(client, base_archives, nom):
    assert client.get(f"{EX}/2026-12/{nom}").status_code == 401


@pytest.mark.parametrize("nom", ["liste.csv", "selection.csv", "liste.pdf"])
def test_nouveaux_exports_regles_de_reunion(client_connecte, base_archives, nom):
    assert client_connecte.get(f"{EX}/2026-13/{nom}").status_code == 422
    r404 = client_connecte.get(f"{EX}/2026-06/{nom}")
    assert r404.status_code == 404 and "Aucune publication pour la réunion de 2026-06" in r404.json()["detail"]


def test_pas_de_selection_pdf(client_connecte, base_archives):
    assert client_connecte.get(f"{EX}/2026-12/selection.pdf").status_code == 404
