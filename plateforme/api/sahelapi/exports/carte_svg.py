"""Carte du Burkina Faso en SVG (600 × 520) : un cercle par marché, coloré par l'échelle des données.

Projection équirectangulaire corrigée de cos(12°) (latitude moyenne du pays) : un degré de longitude vaut
cos(12°) fois un degré de latitude. Couleurs du mode clair (docs/identite/README.md). Le sens est aussi donné
par la forme : anneau brique pour une alerte, cercle vide pour une absence de prévision ; le détail
(▲ ▼ et pourcentage) figure dans le tableau de la note.
"""
import math
from xml.sax.saxutils import escape

from ..modeles import Marche
from ..schemas import LignePrevision
from .contexte import sens, symbole

LARGEUR, HAUTEUR, MARGE = 600, 520, 18
BAS = 74  # hauteur réservée à la légende, en bas du cadre
COS_LAT = math.cos(math.radians(12))
TEXTE = "#1B1F33"
MARQUE = "#2E3A87"
COULEURS = {"baisse": "#8A949B", "stable": "#C9CED2", "hausse": "#EBCB8B", "alerte": "#A63A1E"}
GRAVITE = {"aucune": -1, "baisse": 0, "stable": 1, "hausse": 2, "alerte": 3}

# Contour de repli (rectangle englobant) : sert tant que le contour réel (GeoJSON) n'est pas fourni.
CONTOUR_REPLI = {
    "type": "Polygon",
    "coordinates": [[[-5.52, 9.40], [2.41, 9.40], [2.41, 15.08], [-5.52, 15.08], [-5.52, 9.40]]],
}


def _anneaux(contour: dict) -> list[list[list[float]]]:
    """Anneaux extérieurs et intérieurs d'une géométrie GeoJSON (Polygon, MultiPolygon, Feature, collection)."""
    type_ = contour.get("type")
    if type_ == "FeatureCollection":
        return [a for f in contour.get("features", []) for a in _anneaux(f)]
    if type_ == "Feature":
        return _anneaux(contour.get("geometry") or {})
    if type_ == "Polygon":
        return list(contour["coordinates"])
    if type_ == "MultiPolygon":
        return [a for polygone in contour["coordinates"] for a in polygone]
    return []


def _projeteur(points: list[tuple[float, float]]):
    """Fonction (lon, lat) -> (x, y) ajustée au cadre, dont l'emprise couvre ``points``."""
    xs = [lon * COS_LAT for lon, _ in points]
    ys = [-lat for _, lat in points]
    x0, y0 = min(xs), min(ys)
    echelle = min((LARGEUR - 2 * MARGE) / ((max(xs) - x0) or 1), (HAUTEUR - 2 * MARGE - BAS) / ((max(ys) - y0) or 1))
    dx = (LARGEUR - echelle * (max(xs) - x0)) / 2
    dy = MARGE + (HAUTEUR - 2 * MARGE - BAS - echelle * (max(ys) - y0)) / 2

    def projeter(lon: float, lat: float) -> tuple[float, float]:
        return dx + echelle * (lon * COS_LAT - x0), dy + echelle * (-lat - y0)

    return projeter


def _ligne_marquante(lignes: list[LignePrevision]) -> LignePrevision | None:
    """Ligne la plus forte parmi les céréales du marché (alerte > hausse > stable > baisse), sans prévision exclue."""
    avec = [l for l in lignes if l.prevision is not None]
    return max(avec, key=lambda l: GRAVITE[sens(l)], default=None)


def dessiner(lignes: list[LignePrevision], contour: dict, marches: list[Marche]) -> str:
    """SVG de la carte ; ``lignes`` : grille affichée, ``marches`` : coordonnées des marchés.

    Un marqueur (``class="marqueur"``) par marché ayant une prévision, avec un glyphe de direction
    (▲ ▼ ●, ``class="sens"``) : la couleur ne porte jamais seule la direction. Un anneau
    (``class="anneau"``) entoure les marchés en alerte ; les marchés sans prévision sont des cercles vides.
    """
    anneaux = _anneaux(contour)
    points = [(p[0], p[1]) for a in anneaux for p in a] or [(m.longitude, m.latitude) for m in marches]
    if not points:
        points = [(-5.5, 9.4), (2.4, 15.1)]
    projeter = _projeteur(points)
    chemin = " ".join(
        "M" + " L".join(f"{x:.1f},{y:.1f}" for x, y in (projeter(p[0], p[1]) for p in a)) + " Z" for a in anneaux)
    par_marche: dict[int, list[LignePrevision]] = {}
    for l in lignes:
        par_marche.setdefault(l.market_id, []).append(l)

    f = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {LARGEUR} {HAUTEUR}" width="{LARGEUR}" '
         f'height="{HAUTEUR}" role="img" aria-label="Carte des marchés suivis au Burkina Faso" '
         f'font-family="SahelNoto, sans-serif">']
    if chemin:
        f.append(f'<path d="{chemin}" fill="#F4F5F7" stroke="{MARQUE}" stroke-width="1.5" stroke-linejoin="round"/>')
    etiquettes = []
    for m in sorted(marches, key=lambda m: -m.latitude):
        ls = par_marche.get(m.market_id, [])
        marquante = _ligne_marquante(ls)
        x, y = projeter(m.longitude, m.latitude)
        choisi = any(l.selectionnee for l in ls)
        rayon = 11 if choisi else 6.5
        if marquante is None:
            f.append(f'<circle class="vide" data-marche="{m.market_id}" cx="{x:.1f}" cy="{y:.1f}" r="{rayon}" '
                     f'fill="#FFFFFF" stroke="#8A949B" stroke-width="1.5" stroke-dasharray="2 2"/>')
        else:
            classe = sens(marquante)
            if classe == "alerte":
                f.append(f'<circle class="anneau" data-marche="{m.market_id}" cx="{x:.1f}" cy="{y:.1f}" '
                         f'r="{rayon + 3.5}" fill="none" stroke="{COULEURS["alerte"]}" stroke-width="2"/>')
            contour_choix = TEXTE if choisi else "#FFFFFF"
            f.append(f'<circle class="marqueur" data-marche="{m.market_id}" cx="{x:.1f}" cy="{y:.1f}" r="{rayon}" '
                     f'fill="{COULEURS[classe]}" stroke="{contour_choix}" stroke-width="{2 if choisi else 1}"/>')
            haut = y - rayon - (8 if classe == "alerte" else 3)
            f.append(f'<text class="sens" data-marche="{m.market_id}" x="{x:.1f}" y="{haut:.1f}" font-size="15" '
                     f'text-anchor="middle" font-family="SahelSymboles" fill="{TEXTE}">{symbole(marquante)}</text>')
        if choisi:
            etiquettes.append((x, y, m.nom, rayon))
    for x, y, nom, rayon in etiquettes:
        ancre, dx = ("end", -(rayon + 6)) if x > LARGEUR * 0.62 else ("start", rayon + 6)
        base = f'x="{x + dx:.1f}" y="{y + 6:.1f}" font-size="19" font-weight="bold" text-anchor="{ancre}"'
        # Halo blanc dessiné d'abord (WeasyPrint ignore paint-order), puis le texte.
        f.append(f'<text {base} fill="#FFFFFF" stroke="#FFFFFF" stroke-width="5">{escape(nom)}</text>')
        f.append(f'<text {base} fill="{TEXTE}">{escape(nom)}</text>')
    f.append(_legende())
    f.append("</svg>")
    return "".join(f)


def _legende() -> str:
    """Légende en bas du cadre (deux rangées), avec la mention du Sahel non couvert."""
    sortie = []
    elements = [("baisse", "▼ baisse", MARGE, HAUTEUR - 62), ("stable", "● stable", 150, HAUTEUR - 62),
                ("hausse", "▲ hausse", 270, HAUTEUR - 62), ("alerte", "risque de hausse", 395, HAUTEUR - 62),
                ("aucune", "pas de prévision", MARGE, HAUTEUR - 36)]
    for classe, texte, x, y in elements:
        if classe == "aucune":
            sortie.append(f'<circle cx="{x + 8}" cy="{y}" r="7" fill="#FFFFFF" stroke="#8A949B" '
                          f'stroke-width="1.5" stroke-dasharray="2 2"/>')
        else:
            if classe == "alerte":
                sortie.append(f'<circle cx="{x + 8}" cy="{y}" r="11.5" fill="none" stroke="{COULEURS[classe]}" stroke-width="2.5"/>')
            sortie.append(f'<circle cx="{x + 8}" cy="{y}" r="7" fill="{COULEURS[classe]}"/>')
        sortie.append(f'<text x="{x + 26}" y="{y + 6}" font-size="17" fill="{TEXTE}" '
                      f'font-family="SahelNoto, SahelSymboles, sans-serif">{escape(texte)}</text>')
    sortie.append(f'<circle cx="{200}" cy="{HAUTEUR - 36}" r="10.5" fill="#C9CED2" stroke="{TEXTE}" stroke-width="2"/>')
    sortie.append(f'<text x="218" y="{HAUTEUR - 30}" font-size="17" fill="{TEXTE}">marché sélectionné</text>')
    sortie.append(f'<text x="{MARGE}" y="{HAUTEUR - 8}" font-size="15" fill="#4A5160">'
                  f'Sahel non couvert (13 anciennes régions)</text>')
    return "".join(sortie)
