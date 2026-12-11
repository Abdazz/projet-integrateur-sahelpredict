"""Contour simplifié du Burkina Faso pour la carte (web et note PDF).

Lit le contour national COD-AB (OCHA, HDX, CC BY-IGO) téléchargé par ``src/telecharger_donnees.py``,
le simplifie par l'algorithme de Douglas-Peucker (écrit ici, sans dépendance) et écrit un GeoJSON léger
(une seule entité, coordonnées à 3 décimales) dans ``plateforme/donnees/burkina.geojson``. L'API le lit
pour la note PDF ; le web en reçoit une copie (``web/scripts/copier-contour.mjs``).

Exécution : ``python -m taches.preparer_carte`` (depuis plateforme/).
"""
import json
import math
from pathlib import Path


RACINE = Path(__file__).resolve().parents[2]  # racine du dépôt (aucun réglage de base de données requis)
ENTREE = "data/raw/limites/bfa_admin0.geojson"
SORTIE = "plateforme/donnees/burkina.geojson"
TOLERANCE = 0.01  # degrés (environ 1 km)
DECIMALES = 3


def _distance(p, a, b) -> float:
    """Distance du point p au segment [a, b] (plan des coordonnées, en degrés)."""
    dx, dy = b[0] - a[0], b[1] - a[1]
    if dx == 0 and dy == 0:
        return math.hypot(p[0] - a[0], p[1] - a[1])
    t = max(0.0, min(1.0, ((p[0] - a[0]) * dx + (p[1] - a[1]) * dy) / (dx * dx + dy * dy)))
    return math.hypot(p[0] - (a[0] + t * dx), p[1] - (a[1] + t * dy))


def douglas_peucker(points: list[tuple[float, float]], tolerance: float) -> list[tuple[float, float]]:
    """Ligne simplifiée (extrémités conservées). Version itérative : pas de limite de récursion."""
    if len(points) < 3:
        return list(points)
    garde = [False] * len(points)
    garde[0] = garde[-1] = True
    pile = [(0, len(points) - 1)]
    while pile:
        i, j = pile.pop()
        loin, indice = 0.0, -1
        for k in range(i + 1, j):
            d = _distance(points[k], points[i], points[j])
            if d > loin:
                loin, indice = d, k
        if indice != -1 and loin > tolerance:
            garde[indice] = True
            pile.extend([(i, indice), (indice, j)])
    return [p for p, g in zip(points, garde) if g]


def _simplifier_anneau(anneau: list, tolerance: float) -> list:
    """Anneau fermé : coupé au point le plus éloigné du départ (l'extrémité d'un anneau n'a pas de corde)."""
    points = [(p[0], p[1]) for p in anneau]
    if len(points) > 1 and points[0] == points[-1]:
        points = points[:-1]
    if len(points) < 4:
        return [list(p) for p in points + points[:1]]
    milieu = max(range(len(points)), key=lambda k: math.hypot(points[k][0] - points[0][0], points[k][1] - points[0][1]))
    moitie1 = douglas_peucker(points[: milieu + 1], tolerance)
    moitie2 = douglas_peucker(points[milieu:] + [points[0]], tolerance)
    simple = moitie1[:-1] + moitie2[:-1]
    arrondi: list[list[float]] = []
    for lon, lat in simple:
        p = [round(lon, DECIMALES), round(lat, DECIMALES)]
        if not arrondi or p != arrondi[-1]:
            arrondi.append(p)
    return arrondi + [arrondi[0]]


def _geometrie(geo: dict) -> dict:
    if geo.get("type") == "FeatureCollection":
        return _geometrie(geo["features"][0])
    return geo["geometry"] if geo.get("type") == "Feature" else geo


def simplifier(entree: Path, sortie: Path, tolerance: float = TOLERANCE) -> int:
    """Écrit le contour national simplifié dans ``sortie`` ; renvoie sa taille en octets."""
    g = _geometrie(json.loads(Path(entree).read_text(encoding="utf-8")))
    polygones = [g["coordinates"]] if g["type"] == "Polygon" else g["coordinates"]
    # Les trous éventuels sont conservés ; un anneau réduit à moins de 4 points est abandonné.
    simples = [[a for a in (_simplifier_anneau(r, tolerance) for r in poly) if len(a) >= 4] for poly in polygones]
    simples = [poly for poly in simples if poly]
    geometrie = {"type": "Polygon", "coordinates": simples[0]} if len(simples) == 1 else {
        "type": "MultiPolygon", "coordinates": simples}
    sortie = Path(sortie)
    sortie.parent.mkdir(parents=True, exist_ok=True)
    sortie.write_text(
        json.dumps({"type": "FeatureCollection", "features": [
            {"type": "Feature", "properties": {"nom": "Burkina Faso"}, "geometry": geometrie}]},
            separators=(",", ":"), ensure_ascii=False) + "\n", encoding="utf-8")
    return sortie.stat().st_size


def main() -> None:
    taille = simplifier(RACINE / ENTREE, RACINE / SORTIE)
    print(f"{SORTIE} : {taille} octets")


if __name__ == "__main__":
    main()
