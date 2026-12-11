"""Exports Excel (openpyxl) : sélection du mois et liste complète, nombres en cellules numériques."""
import io

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.worksheet import Worksheet

from ..libelles import libelle_cereale, libelle_region
from ..schemas import LignePrevision
from .contexte import (
    AUCUNE_PREVISION, AUCUNE_SELECTION, AVERTISSEMENT, RISQUE, SANS_PREVISION, SOURCE, Contexte, mois_en_clair,
    nettoyer,
)

ENTETES = (
    "Marché", "Région", "Céréale", "Mois cible", "Dernier prix (FCFA/kg)", "Prévision (FCFA/kg)",
    "Intervalle à 80 % : borne basse (FCFA/kg)", "Intervalle à 80 % : borne haute (FCFA/kg)",
    "Variation prévue (%)", "Risque de hausse", "Valeur de l'autre méthode (FCFA/kg)", "Autre méthode",
    "Observation",
)
NUMERIQUES = {"Dernier prix (FCFA/kg)", "Prévision (FCFA/kg)", "Intervalle à 80 % : borne basse (FCFA/kg)",
              "Intervalle à 80 % : borne haute (FCFA/kg)", "Variation prévue (%)",
              "Valeur de l'autre méthode (FCFA/kg)"}
CARACTERES_DE_FORMULE = ("=", "+", "-", "@", "\t", "\r")


def _texte(cellule, valeur: str) -> None:
    """Écrit un texte saisi par l'utilisateur sans jamais l'interpréter comme une formule.

    Une valeur commençant par =, +, - ou @ serait exécutée par Excel : on la force en type texte
    (« s ») et on active le préfixe d'apostrophe du style, pour qu'elle reste affichée telle quelle.
    """
    valeur = nettoyer(valeur)  # les caractères de contrôle sont illégaux dans un classeur
    cellule.value = valeur
    if valeur.startswith(CARACTERES_DE_FORMULE):
        cellule.data_type = "s"
        cellule.quotePrefix = True


def entetes(avec_note: bool) -> list[str]:
    """En-têtes de la grille exportée (classeur et CSV) ; la sélection ajoute la colonne « Note »."""
    return list(ENTETES) + (["Note"] if avec_note else [])


def valeurs_ligne(l: LignePrevision) -> list:
    """Valeurs d'une ligne de la grille, dans l'ordre de ``ENTETES`` (partagées par le classeur et le CSV)."""
    if l.prevision is None:
        return [l.marche, libelle_region(l.region), libelle_cereale(l.cereale), mois_en_clair(l.mois_cible), l.dernier_prix, None, None, None, None, "", None, "",
                SANS_PREVISION]
    return [l.marche, libelle_region(l.region), libelle_cereale(l.cereale), mois_en_clair(l.mois_cible), l.dernier_prix, l.prevision, l.borne_basse,
            l.borne_haute, l.variation_pct, RISQUE if l.alerte else "", l.reference, l.libelle_reference, ""]


def _feuille_donnees(wb: Workbook, titre: str, lignes: list[LignePrevision], message_vide: str | None,
                     notes: dict | None) -> Worksheet:
    ws = wb.create_sheet(titre)
    noms = entetes(notes is not None)
    ws.append(noms)
    for c in ws[1]:
        c.font = Font(bold=True, color="FFFFFF")
        c.fill = PatternFill("solid", fgColor="2E3A87")
        c.alignment = Alignment(wrap_text=True, vertical="bottom")
    if not lignes:
        ws.append([message_vide])
    for l in lignes:
        ws.append(valeurs_ligne(l) + ([""] if notes is not None else []))
        ligne = ws.max_row
        for i, nom in enumerate(noms, start=1):
            c = ws.cell(ligne, i)
            if nom in NUMERIQUES and c.value is not None:
                c.number_format = "+0.0;-0.0;0.0" if nom.startswith("Variation") else "#,##0.0"
        if notes is not None:
            _texte(ws.cell(ligne, len(noms)), notes.get((l.market_id, l.cereale), ""))
    ws.append([SOURCE])
    ws.cell(ws.max_row, 1).font = Font(italic=True)
    for i, nom in enumerate(noms, start=1):
        ws.column_dimensions[get_column_letter(i)].width = 14 if nom in NUMERIQUES else 22
    ws.column_dimensions["A"].width = 20
    ws.row_dimensions[1].height = 45
    ws.freeze_panes = "A2"
    return ws


def _informations(wb: Workbook, ctx: Contexte) -> None:
    ws = wb.create_sheet("Informations")
    lignes = [
        ("Réunion de", mois_en_clair(ctx.mois_reunion)), ("Mois programmé", mois_en_clair(ctx.mois_cible)),
        ("Horizon (mois)", ctx.horizon), ("Dernier mois de prix utilisé", mois_en_clair(ctx.mois_origine) if ctx.mois_origine else ""),
        ("Grandeur affichée", "aucune prévision" if ctx.sans_prevision_possible else ctx.methode_affichee),
        ("État du suivi", ctx.etat.message),
        ("Règle d'alerte", ctx.regle_alerte or "aucune prévision affichée"),
        ("Intervalle à 80 %", ctx.etat.methode_intervalle or "aucune prévision affichée"),
        ("Édité le", ctx.edite_le.strftime("%d/%m/%Y")),
        ("Avertissement", AVERTISSEMENT), ("Source", SOURCE),
    ]
    for cle, valeur in lignes:
        ws.append([cle, valeur])
        ws.cell(ws.max_row, 1).font = Font(bold=True)
    ws.column_dimensions["A"].width = 30
    ws.column_dimensions["B"].width = 110


def _octets(wb: Workbook) -> bytes:
    tampon = io.BytesIO()
    wb.save(tampon)
    return tampon.getvalue()


def _classeur() -> Workbook:
    wb = Workbook()
    wb.remove(wb.active)
    return wb


def selection(ctx: Contexte) -> bytes:
    """Classeur de la sélection du compte : une ligne par marché et céréale choisis, avec la note."""
    wb = _classeur()
    vide = AUCUNE_PREVISION if ctx.sans_prevision_possible else AUCUNE_SELECTION
    _feuille_donnees(wb, "Sélection", ctx.choisies, vide, ctx.notes)
    _informations(wb, ctx)
    return _octets(wb)


def liste(ctx: Contexte) -> bytes:
    """Classeur de la grille complète affichée pour la réunion (40 marchés × 3 céréales)."""
    wb = _classeur()
    _feuille_donnees(wb, "Liste", ctx.lignes, AUCUNE_PREVISION, None)
    _informations(wb, ctx)
    return _octets(wb)
