"""Tests des exports : note de réunion PDF, sélection et liste Excel, carte SVG."""
import io
import re

import pytest
from openpyxl import load_workbook
from pypdf import PdfReader

from sahelapi import confiance
from sahelapi.confiance import EtatConfiance
from sahelapi.exports import carte_svg
from sahelapi.modeles import Marche, Prevision, Selection
from sahelapi.schemas import LignePrevision, Qualite

EX = "/api/v1/exports"
SOURCE = "Source : PAM, Burkina Faso - Food Prices (HDX), licence CC BY-IGO"
AVERTISSEMENT = "Aide à la décision : ne remplace ni l'avis de l'analyste ni les enquêtes de terrain."
PDF_MIME = "application/pdf"
XLSX_MIME = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"


def texte_pdf(contenu: bytes) -> str:
    return " ".join(p.extract_text() for p in PdfReader(io.BytesIO(contenu)).pages)


def cellules(contenu: bytes) -> str:
    wb = load_workbook(io.BytesIO(contenu))
    return " | ".join(str(c.value) for ws in wb for ligne in ws.iter_rows() for c in ligne if c.value is not None)


def _selectionner(bd, compte_id, *elements, notes=None):
    for nom, cereale in elements:
        mid = bd.query(Marche).filter(Marche.nom == nom).one().market_id
        bd.add(Selection(compte_id=compte_id, mois_reunion="2026-12", market_id=mid, cereale=cereale,
                         note=(notes or {}).get((nom, cereale), "")))
    bd.commit()


def _compte_id(bd):
    return bd.execute(__import__("sqlalchemy").text("select id from comptes")).scalar()


def _lignes(client):
    return client.get("/api/v1/reunions/2026-12").json()["lignes"]


def test_pdf_contenu(client_connecte, base_archives):
    lignes = _lignes(client_connecte)
    # Les archives n'ont aucune alerte : on en force une en base pour la première ligne avec prévision.
    cible = next(l for l in lignes if l["prevision"] is not None and l["marche"] != "Boromo")
    base_archives.query(Prevision).filter(
        Prevision.market_id == cible["market_id"], Prevision.cereale == cible["cereale"],
        Prevision.mois_cible == "2027-01").update({"alerte": True})
    base_archives.commit()
    alerte = next(l for l in _lignes(client_connecte) if l["alerte"])
    sans = next(l for l in lignes if l["prevision"] is None)
    _selectionner(base_archives, _compte_id(base_archives), ("Boromo", "mil"),
                  (alerte["marche"], alerte["cereale"]), (sans["marche"], sans["cereale"]))
    r = client_connecte.get(f"{EX}/2026-12/note.pdf")
    assert r.status_code == 200 and r.headers["content-type"] == PDF_MIME
    assert r.headers["content-disposition"] == 'attachment; filename="SahelPredict_note_2026-12.pdf"'
    assert r.content.startswith(b"%PDF")
    t = texte_pdf(r.content)
    for attendu in ("Note de réunion", "Boromo", "risque de hausse", "CC BY-IGO", "pas de prévision",
                    "Intervalle à 80\xa0%", "décembre 2026", "janvier 2027", "FCFA/kg", AVERTISSEMENT, SOURCE):
        assert attendu in t, attendu
    assert "▼" in t and "●" in t and "▶" not in t   # la flèche suit le signe de la variation
    assert "dont 1 avec risque de hausse" in t


def test_pdf_ligne_sans_prevision_hors_alerte(client_connecte, base_archives):             # Review Focus n° 2
    sans = next(l for l in _lignes(client_connecte) if l["prevision"] is None)
    _selectionner(base_archives, _compte_id(base_archives), (sans["marche"], sans["cereale"]))
    t = texte_pdf(client_connecte.get(f"{EX}/2026-12/note.pdf").content)
    assert "pas de prévision" in t and "avec risque de hausse" not in t


def test_pdf_echappe_la_note(client_connecte, base_archives):
    _selectionner(base_archives, _compte_id(base_archives), ("Boromo", "mil"),
                  notes={("Boromo", "mil"): "<b>gras</b> & <script>x</script>"})
    t = texte_pdf(client_connecte.get(f"{EX}/2026-12/note.pdf").content)
    assert "<b>gras</b>" in t and "<script>x</script>" in t


def test_exports_selection_vide(client_connecte, base_archives):                           # Review Focus n° 5
    pdf = client_connecte.get(f"{EX}/2026-12/note.pdf")
    assert pdf.status_code == 200 and "Aucun marché sélectionné pour cette réunion" in texte_pdf(pdf.content)
    xlsx = client_connecte.get(f"{EX}/2026-12/selection.xlsx")
    assert xlsx.status_code == 200 and "Aucun marché sélectionné pour cette réunion" in cellules(xlsx.content)


def test_excel_liste(client_connecte, base_archives):
    r = client_connecte.get(f"{EX}/2026-12/liste.xlsx")
    assert r.status_code == 200 and r.headers["content-type"] == XLSX_MIME
    assert r.headers["content-disposition"] == 'attachment; filename="SahelPredict_liste_2026-12.xlsx"'
    ws = load_workbook(io.BytesIO(r.content))["Liste"]
    entetes = [c.value for c in ws[1]]
    assert entetes[0] == "Marché" and "Région" in entetes and "Risque de hausse" in entetes
    donnees = [ligne for ligne in ws.iter_rows(min_row=2, values_only=True) if ligne[0] and not str(ligne[0]).startswith("Source")]
    assert len(donnees) == 120
    assert str(ws.cell(ws.max_row, 1).value).startswith("Source : PAM")
    colonne = entetes.index("Prévision (FCFA/kg)")
    nombres = [l[colonne] for l in donnees if l[colonne] is not None]
    assert nombres and all(isinstance(n, (int, float)) for n in nombres)
    absentes = [l for l in donnees if l[colonne] is None]
    assert absentes and all("pas de prévision" in l for l in absentes)
    alertes = [l for l in donnees if l[entetes.index("Risque de hausse")] == "risque de hausse"]
    assert len(alertes) == client_connecte.get("/api/v1/reunions/2026-12").json()["chiffres"]["alertes"]


def test_excel_selection_et_notes(client_connecte, base_archives):
    _selectionner(base_archives, _compte_id(base_archives), ("Boromo", "mil"), ("Boromo", "mais"),
                  notes={("Boromo", "mil"): "à surveiller"})
    r = client_connecte.get(f"{EX}/2026-12/selection.xlsx")
    assert r.headers["content-disposition"] == 'attachment; filename="SahelPredict_selection_2026-12.xlsx"'
    ws = load_workbook(io.BytesIO(r.content))["Sélection"]
    donnees = [l for l in ws.iter_rows(min_row=2, values_only=True) if l[0] == "Boromo"]
    assert len(donnees) == 2
    assert any("à surveiller" in l for l in donnees)
    assert str(ws.cell(ws.max_row, 1).value).startswith("Source : PAM")


def test_excel_injection_de_formule(client_connecte, base_archives):
    notes = {("Boromo", "mil"): "=HYPERLINK(\"http://x\",\"a\")", ("Boromo", "mais"): "+1+1",
             ("Boromo", "sorgho"): "@SUM(1)"}
    _selectionner(base_archives, _compte_id(base_archives), ("Boromo", "mil"), ("Boromo", "mais"),
                  ("Boromo", "sorgho"), notes=notes)
    ws = load_workbook(io.BytesIO(client_connecte.get(f"{EX}/2026-12/selection.xlsx").content))["Sélection"]
    colonne = [c.value for c in ws[1]].index("Note")
    trouvees = {ws.cell(i, colonne + 1).value: ws.cell(i, colonne + 1) for i in range(2, ws.max_row)}
    for valeur in notes.values():
        cellule = trouvees[valeur]
        assert cellule.data_type == "s" and cellule.value == valeur


def test_exports_personnels(client_connecte, base_archives, bd):
    from tests.conftest import creer_compte_actif
    autre = creer_compte_actif(bd, "autre@example.org")
    _selectionner(bd, autre.id, ("Boromo", "mil"))
    assert "Aucun marché sélectionné pour cette réunion" in cellules(
        client_connecte.get(f"{EX}/2026-12/selection.xlsx").content)


def test_regles_de_reunion(client_connecte, base_archives):
    for nom in ("note.pdf", "selection.xlsx", "liste.xlsx"):
        assert client_connecte.get(f"{EX}/2026-13/{nom}").status_code == 422
        r404 = client_connecte.get(f"{EX}/2026-06/{nom}")
        assert r404.status_code == 404 and "Aucune publication pour la réunion de 2026-06" in r404.json()["detail"]
    assert client_connecte.get(f"{EX}/2026-12/autre.pdf").status_code == 404


def test_donnees_trop_anciennes(client_connecte, base_archives):
    r = client_connecte.get(f"{EX}/2027-06/note.pdf")
    assert r.status_code == 200
    t = texte_pdf(r.content)
    assert "Les derniers prix publiés datent de trop longtemps" in t and "Aucune prévision" in t
    xlsx = client_connecte.get(f"{EX}/2027-06/liste.xlsx")
    assert xlsx.status_code == 200
    assert "Aucune prévision n'est affichée pour cette réunion" in cellules(xlsx.content)


def test_mode_reference_exporte_la_grille_affichee(client_connecte, base_archives, monkeypatch):
    monkeypatch.setattr(confiance, "etat_reunion", lambda bd, h, avant=None: EtatConfiance(
        "reference", "reference", confiance.MESSAGE_REFERENCE, False, None, None, 3))
    ws = load_workbook(io.BytesIO(client_connecte.get(f"{EX}/2026-12/liste.xlsx").content))["Liste"]
    entetes = [c.value for c in ws[1]]
    affichee = next(l for l in client_connecte.get("/api/v1/reunions/2026-12").json()["lignes"]
                    if l["cereale"] == "mil" and l["prevision"] is not None)
    ligne_x = next(l for l in ws.iter_rows(min_row=2, values_only=True)
                   if l[0] == affichee["marche"] and l[2] == "mil")
    assert ligne_x[entetes.index("Prévision (FCFA/kg)")] == pytest.approx(affichee["prevision"])
    assert ligne_x[entetes.index("Autre méthode")] == "modèle"
    t = texte_pdf(client_connecte.get(f"{EX}/2026-12/note.pdf").content)
    assert "affiche la référence" in t


def test_exports_exigent_une_session(client, base_archives):
    for nom in ("note.pdf", "selection.xlsx", "liste.xlsx"):
        assert client.get(f"{EX}/2026-12/{nom}").status_code == 401


# --- carte SVG ---

def _ligne(mid, variation, alerte=False, prevision=True):
    return LignePrevision(
        market_id=mid, marche=f"M{mid}", region="R", cereale="mil", mois_origine="2026-10",
        mois_cible="2027-01", horizon=3, dernier_prix=200.0, prevision=210.0 if prevision else None,
        borne_basse=None, borne_haute=None, variation_pct=variation if prevision else None, alerte=alerte,
        reference=None, libelle_reference="naïve corrigée", motif_absence=None if prevision else "x",
        qualite=Qualite(figees_24m=0, manquants_24m=0, suspects_24m=0), selectionnee=mid == 1)


def test_carte_svg_contour_de_repli():
    marches = [Marche(market_id=i, nom=f"M{i}", region="R", latitude=11 + i, longitude=-2 + i * 0.5)
               for i in (1, 2, 3, 4, 5)]
    lignes = [_ligne(1, -5.0), _ligne(2, 0.5), _ligne(3, 4.0), _ligne(4, 9.0, alerte=True), _ligne(5, 0, prevision=False)]
    svg = carte_svg.dessiner(lignes, carte_svg.CONTOUR_REPLI, marches)
    assert svg.startswith("<svg") and 'viewBox="0 0 600 520"' in svg
    for couleur in ("#8A949B", "#C9CED2", "#EBCB8B", "#A63A1E"):
        assert couleur in svg
    assert "Sahel non couvert" in svg and "<path" in svg
    # un marqueur par marché ayant une prévision (identifié par son numéro), aucun pour le marché sans prévision
    assert sorted(re.findall(r'class="marqueur" data-marche="(\d+)"', svg)) == ["1", "2", "3", "4"]
    # l'anneau n'existe que pour l'alerte (marché 4)
    assert re.findall(r'class="anneau" data-marche="(\d+)"', svg) == ["4"]
    # un glyphe de direction par marqueur : ▼ pour -5 %, ● pour +0,5 %, ▲ pour +4 % et +9 %
    glyphes = dict(re.findall(r'class="sens" data-marche="(\d+)"[^>]*>([^<]+)<', svg))
    assert glyphes == {"1": "▼", "2": "●", "3": "▲", "4": "▲"}
    assert "font-family=\"SahelSymboles\"" in svg


def test_carte_sans_marqueur_echoue_au_test():
    """Garde-fou : une carte sans marché ne contient aucun marqueur (le test ci-dessus la rejetterait)."""
    svg = carte_svg.dessiner([], carte_svg.CONTOUR_REPLI, [])
    assert 'class="marqueur"' not in svg


def test_carte_svg_echappe_les_noms():
    marches = [Marche(market_id=1, nom="A<b>&", region="R", latitude=12, longitude=-1)]
    svg = carte_svg.dessiner([_ligne(1, 1.0)], carte_svg.CONTOUR_REPLI, marches)
    assert "A<b>&" not in svg and "A&lt;b&gt;&amp;" in svg


# --- Arrondi des prix et variations : le même que l'affichage web (demi vers l'extérieur) ---

@pytest.mark.parametrize("x, decimales, attendu", [
    (170.5, 0, "171"), (171.5, 0, "172"), (1234.5, 0, "1 235"), (2.25, 1, "2,3"),
    (0.15, 1, "0,2"), (1.45, 1, "1,5"), (2.675, 2, "2,68"), (169.4, 0, "169"), (None, 0, ""),
])
def test_nombre_fr_arrondit_comme_le_web(x, decimales, attendu):
    """Mêmes résultats que ``Intl.NumberFormat("fr-FR")`` (``formatNombre`` du site), qui arrondit la valeur
    décimale affichée demi vers l'extérieur : 170,5 donne 171 (et non 170, arrondi bancaire de Python)."""
    from sahelapi.exports.contexte import nombre_fr

    assert nombre_fr(x, decimales) == attendu


@pytest.mark.parametrize("x, attendu", [
    (2.25, "+2,3 %"), (-2.25, "-2,3 %"), (0.04, "0,0 %"), (-0.04, "0,0 %"), (0.05, "+0,1 %"),
    (-3.0, "-3,0 %"),
])
def test_variation_fr_comme_le_web(x, attendu):
    """Comme ``formatPct`` du site : signe explicite, aucun signe quand la valeur arrondie est nulle (sert au PDF
    et aux lignes de risque du courriel de publication)."""
    from sahelapi.exports.contexte import variation_fr

    assert variation_fr(x) == attendu


def _prix_en_demi(bd, nom="Boromo", cereale="mais"):
    """Prix « en demi » pour la réunion de décembre 2026 : dernier prix 312,5, prévision 340,5 (référence aussi),
    intervalle 300,5 à 380,5 FCFA/kg. Le site affiche 313, 341, 301 et 381."""
    mid = bd.query(Marche).filter(Marche.nom == nom).one().market_id
    n = bd.query(Prevision).filter(Prevision.market_id == mid, Prevision.cereale == cereale,
                                   Prevision.mois_cible == "2027-01").update(
        {"dernier_prix": 312.5, "prevision": 340.5, "naive_corrigee": 340.5, "borne_basse": 300.5,
         "borne_haute": 380.5})
    assert n >= 1
    bd.commit()
    return mid


def test_pdf_arrondit_les_prix_comme_le_web(client_connecte, base_archives):
    _prix_en_demi(base_archives)
    ligne = next(l for l in _lignes(client_connecte) if (l["marche"], l["cereale"]) == ("Boromo", "mais"))
    assert (ligne["dernier_prix"], ligne["prevision"]) == (312.5, 340.5)  # valeurs servies au site
    _selectionner(base_archives, _compte_id(base_archives), ("Boromo", "mais"))
    t = texte_pdf(client_connecte.get(f"{EX}/2026-12/note.pdf").content)
    for attendu in ("313", "341", "301 à 381"):
        assert attendu in t, attendu
    for arrondi_bancaire in ("312", "340", "300 à 380"):
        assert arrondi_bancaire not in t, arrondi_bancaire


def test_excel_garde_la_valeur_servie(client_connecte, base_archives):
    """Le classeur garde la valeur servie au site (une décimale, format « #,##0.0 ») : 312,5 s'affiche 312,5,
    jamais 312 ; aucun arrondi propre au classeur."""
    _prix_en_demi(base_archives)
    ws = load_workbook(io.BytesIO(client_connecte.get(f"{EX}/2026-12/liste.xlsx").content))["Liste"]
    entetes = [c.value for c in ws[1]]
    ligne = next(r for r in ws.iter_rows(min_row=2) if r[0].value == "Boromo" and r[2].value == "maïs")
    for titre, valeur in (("Prévision (FCFA/kg)", 340.5), ("Dernier prix (FCFA/kg)", 312.5)):
        cellule = ligne[entetes.index(titre)]
        assert cellule.value == valeur and cellule.number_format == "#,##0.0", titre
