"""Génère les fichiers SVG du logo SahelPredict (soleil-histogramme, indigo et ocre).

Usage : python docs/identite/generer_logo.py docs/identite/logo
Le nom « SahelPredict » est converti en contours (police Noto Sans, licence SIL OFL 1.1)
pour que le rendu ne dépende pas des polices installées. Dépendance : fontTools.
"""
import math
import sys
from pathlib import Path

from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.pens.transformPen import TransformPen
from fontTools.ttLib import TTFont

SORTIE = Path(sys.argv[1])
SORTIE.mkdir(parents=True, exist_ok=True)

PALETTES = {
    "clair": {"marque": "#2E3A87", "prevision": "#D08A1E", "texte": "#1B1F33"},
    "sombre": {"marque": "#9AA6FF", "prevision": "#F0B04A", "texte": "#E7E9F3"},
    "noir": {"marque": "#000000", "prevision": "#000000", "texte": "#000000"},
    "blanc": {"marque": "#FFFFFF", "prevision": "#FFFFFF", "texte": "#FFFFFF"},
}

# Géométrie du symbole (repère 64 x 48, origine en haut à gauche)
CX, CY = 32.0, 37.0          # centre du disque, posé juste au-dessus de l'horizon
R_DISQUE = 11.0
R_DEPART = 15.5              # départ des rayons
EP_RAYON = 4.5
HORIZON_Y = 42.0
EP_HORIZON = 3.5
# (angle en degrés, rayon d'arrivée) : longueurs inégales, comme des barres de graphique ;
# le dernier, le plus long, est la prévision.
RAYONS = [(165, 22.0), (135, 26.0), (105, 24.0), (75, 27.5), (45, 25.5)]
RAYON_PREVISION = (15, 29.5)


def point(angle, r):
    a = math.radians(angle)
    return CX + r * math.cos(a), CY - r * math.sin(a)


# Version simplifiée pour les très petites tailles (32 px et moins) : 3 rayons épais + prévision
RAYONS_SIMPLES = [(145, 25.0), (95, 27.0), (50, 25.5)]
RAYON_PREVISION_SIMPLE = (12, 29.5)


def symbole(marque, prevision, decal_x=0.0, decal_y=0.0, echelle=1.0, simplifie=False):
    """Éléments SVG du symbole, dans un groupe transformé."""
    rayons, rayon_prev = (RAYONS_SIMPLES, RAYON_PREVISION_SIMPLE) if simplifie else (RAYONS, RAYON_PREVISION)
    ep_rayon, ep_horizon, r_disque = (6.5, 5.0, 12.0) if simplifie else (EP_RAYON, EP_HORIZON, R_DISQUE)
    lignes = []
    for ang, r in rayons:
        x1, y1 = point(ang, R_DEPART + (1.5 if simplifie else 0))
        x2, y2 = point(ang, r)
        lignes.append(f'<line x1="{x1:.2f}" y1="{y1:.2f}" x2="{x2:.2f}" y2="{y2:.2f}"/>')
    ang, r = rayon_prev
    x1, y1 = point(ang, R_DEPART + (1.5 if simplifie else 0))
    x2, y2 = point(ang, r)
    return (
        f'<g transform="translate({decal_x:.2f} {decal_y:.2f}) scale({echelle:.4f})">'
        f'<path d="M{CX - r_disque:.2f},{CY:.2f} A{r_disque},{r_disque} 0 0 1 {CX + r_disque:.2f},{CY:.2f} Z" fill="{marque}"/>'
        f'<line x1="4" y1="{HORIZON_Y}" x2="60" y2="{HORIZON_Y}" stroke="{marque}" stroke-width="{ep_horizon}" stroke-linecap="round"/>'
        f'<g stroke="{marque}" stroke-width="{ep_rayon}" stroke-linecap="round">{"".join(lignes)}</g>'
        f'<line x1="{x1:.2f}" y1="{y1:.2f}" x2="{x2:.2f}" y2="{y2:.2f}" stroke="{prevision}" stroke-width="{ep_rayon}" stroke-linecap="round"/>'
        "</g>"
    )


def texte_en_contours(texte, police, taille, x, y_ligne):
    """Renvoie (chemin SVG, largeur) du texte converti en contours."""
    fonte = TTFont(police)
    jeu = fonte.getGlyphSet()
    cmap = fonte.getBestCmap()
    k = taille / fonte["head"].unitsPerEm
    hmtx = fonte["hmtx"]
    chemins, curseur = [], 0.0
    for car in texte:
        nom = cmap[ord(car)]
        stylo = SVGPathPen(jeu)
        # Inversion de l'axe vertical (police : y vers le haut ; SVG : y vers le bas)
        jeu[nom].draw(TransformPen(stylo, (k, 0, 0, -k, x + curseur, y_ligne)))
        chemins.append(stylo.getCommands())
        curseur += hmtx[nom][0] * k
    return " ".join(chemins), curseur


GRAS = "/usr/share/fonts/truetype/noto/NotoSans-Bold.ttf"
NORMAL = "/usr/share/fonts/truetype/noto/NotoSans-Regular.ttf"


def ecrire(nom, largeur, hauteur, contenu, fond=None):
    rect = f'<rect width="{largeur}" height="{hauteur}" fill="{fond}"/>' if fond else ""
    svg = (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {largeur:.1f} {hauteur:.1f}" '
        f'width="{largeur:.1f}" height="{hauteur:.1f}" role="img" aria-label="SahelPredict">'
        f"<title>SahelPredict</title>{rect}{contenu}</svg>\n"
    )
    (SORTIE / nom).write_text(svg, encoding="utf-8")


# 1. Symbole seul (64 x 48)
for variante, p in PALETTES.items():
    ecrire(f"symbole_{variante}.svg", 64, 48, symbole(p["marque"], p["prevision"]))

# 2. Logo horizontal : « Sahel » en gras (couleur du texte), « Predict » en normal (couleur de marque)
TAILLE, X0, BASE = 30.0, 74.0, 34.0
for variante, p in PALETTES.items():
    d1, l1 = texte_en_contours("Sahel", GRAS, TAILLE, X0, BASE)
    d2, l2 = texte_en_contours("Predict", NORMAL, TAILLE, X0 + l1, BASE)
    contenu = (
        symbole(p["marque"], p["prevision"])
        + f'<path d="{d1}" fill="{p["texte"]}"/>'
        + f'<path d="{d2}" fill="{p["marque"]}"/>'
    )
    ecrire(f"logo_horizontal_{variante}.svg", X0 + l1 + l2 + 4, 48, contenu)

# 3. Icônes d'application (1024 x 1024)
COTE = 1024
ech = COTE * 0.68 / 64
icone = symbole("#FFFFFF", "#F0B04A", (COTE - 64 * ech) / 2, (COTE - 48 * ech) / 2 - 10, ech)
ecrire("icone_app.svg", COTE, COTE, icone, fond="#2E3A87")
ecrire("icone_app_arrondie.svg", COTE, COTE,
       f'<rect width="{COTE}" height="{COTE}" rx="{COTE * 0.225:.0f}" fill="#2E3A87"/>' + icone)
# Icône adaptative Android : symbole seul, dans la zone de sécurité centrale
ech_a = COTE * 0.50 / 64
ecrire("icone_app_android_premier_plan.svg", COTE, COTE,
       symbole("#FFFFFF", "#F0B04A", (COTE - 64 * ech_a) / 2, (COTE - 48 * ech_a) / 2, ech_a))

# 4. Versions simplifiées pour les petites tailles (favicon, onglet, barre d'état)
for variante in ("clair", "sombre"):
    p = PALETTES[variante]
    ecrire(f"symbole_petit_{variante}.svg", 64, 48, symbole(p["marque"], p["prevision"], simplifie=True))
ech_p = COTE * 0.74 / 64
ecrire("icone_petite_arrondie.svg", COTE, COTE,
       f'<rect width="{COTE}" height="{COTE}" rx="{COTE * 0.225:.0f}" fill="#2E3A87"/>'
       + symbole("#FFFFFF", "#F0B04A", (COTE - 64 * ech_p) / 2, (COTE - 48 * ech_p) / 2 - 20, ech_p, simplifie=True))

print("Fichiers écrits :", ", ".join(sorted(f.name for f in SORTIE.glob("*.svg"))))
