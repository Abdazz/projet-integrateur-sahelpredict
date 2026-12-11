"""Exports CSV pour Excel en français : mêmes colonnes, même ordre et mêmes valeurs que les classeurs.

Format : UTF-8 avec BOM (Excel reconnaît l'encodage), séparateur « ; », virgule décimale, fins de ligne CRLF,
champs entre guillemets seulement si nécessaire. Aucune formule : une cellule texte commençant par =, +, -, @,
une tabulation ou un retour chariot est préfixée d'une apostrophe (injection de formules).
"""
import csv
import io

from ..schemas import LignePrevision
from .contexte import AUCUNE_PREVISION, AUCUNE_SELECTION, SOURCE, Contexte, nettoyer, nombre_fr
from .excel import CARACTERES_DE_FORMULE, NUMERIQUES, entetes, valeurs_ligne

BOM = "﻿"


def _texte(valeur: str) -> str:
    """Texte sans caractère de contrôle, jamais interprété comme une formule par le tableur."""
    valeur = nettoyer(valeur)
    return "'" + valeur if valeur.startswith(CARACTERES_DE_FORMULE) else valeur


def _nombre(x: float) -> str:
    """Nombre à une décimale (affichage « #,##0.0 » du classeur), virgule décimale, sans séparateur de milliers
    (Excel en français relit alors la cellule comme un nombre). Même arrondi que le site et le PDF."""
    return nombre_fr(x, 1).replace(" ", "")


def _cellule(nom: str, valeur) -> str:
    if valeur is None:
        return ""
    if nom in NUMERIQUES and isinstance(valeur, (int, float)):
        return _nombre(valeur)
    return _texte(str(valeur))


def _document(noms: list[str], lignes: list[LignePrevision], message_vide: str, notes: dict | None) -> bytes:
    tampon = io.StringIO(newline="")
    ecrivain = csv.writer(tampon, delimiter=";", quoting=csv.QUOTE_MINIMAL, lineterminator="\r\n")
    ecrivain.writerow(noms)
    if not lignes:
        ecrivain.writerow([_texte(message_vide)])
    for l in lignes:
        valeurs = valeurs_ligne(l) + ([notes.get((l.market_id, l.cereale), "")] if notes is not None else [])
        ecrivain.writerow([_cellule(nom, v) for nom, v in zip(noms, valeurs)])
    ecrivain.writerow([_texte(SOURCE)])
    return (BOM + tampon.getvalue()).encode("utf-8")


def selection(ctx: Contexte) -> bytes:
    """CSV de la sélection du compte (colonne « Note » comprise), comme la feuille « Sélection » du classeur."""
    vide = AUCUNE_PREVISION if ctx.sans_prevision_possible else AUCUNE_SELECTION
    return _document(entetes(True), ctx.choisies, vide, ctx.notes)


def liste(ctx: Contexte) -> bytes:
    """CSV de la grille complète affichée pour la réunion, comme la feuille « Liste » du classeur."""
    return _document(entetes(False), ctx.lignes, AUCUNE_PREVISION, None)
