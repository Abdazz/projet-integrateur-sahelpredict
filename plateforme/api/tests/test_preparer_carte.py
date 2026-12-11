"""Contour simplifié du Burkina : Douglas-Peucker, taille, boîte englobante, et usage dans la note PDF."""
import json
import re
from pathlib import Path

import pytest

from sahelapi.config import reglages
from sahelapi.exports import carte_svg, pdf
from taches import preparer_carte

ENTREE = reglages().racine_depot / preparer_carte.ENTREE
SORTIE = reglages().racine_depot / preparer_carte.SORTIE


def _points(geo: dict) -> list[list[float]]:
    g = geo["features"][0]["geometry"] if geo["type"] == "FeatureCollection" else geo["geometry"]
    polygones = [g["coordinates"]] if g["type"] == "Polygon" else g["coordinates"]
    return [p for poly in polygones for anneau in poly for p in anneau]


def test_douglas_peucker_garde_les_extremites_et_les_coins():
    ligne = [(0.0, 0.0), (1.0, 0.001), (2.0, 0.0), (3.0, 0.0), (4.0, 2.0)]
    assert preparer_carte.douglas_peucker(ligne, 0.01) == [(0.0, 0.0), (3.0, 0.0), (4.0, 2.0)]
    assert preparer_carte.douglas_peucker(ligne[:2], 0.5) == ligne[:2]


@pytest.mark.skipif(not ENTREE.exists(), reason="data/raw/limites non téléchargé (src/telecharger_donnees.py)")
def test_simplifier(tmp_path):
    sortie = tmp_path / "burkina.geojson"
    taille = preparer_carte.simplifier(ENTREE, sortie)
    assert taille == sortie.stat().st_size and taille < 60_000
    geo = json.loads(sortie.read_text(encoding="utf-8"))
    assert geo["type"] == "FeatureCollection" and len(geo["features"]) == 1
    assert geo["features"][0]["geometry"]["type"] in ("Polygon", "MultiPolygon")
    source = _points(json.loads(ENTREE.read_text(encoding="utf-8")))
    points = _points(geo)
    for i in (0, 1):
        assert abs(min(p[i] for p in points) - min(p[i] for p in source)) <= 0.05
        assert abs(max(p[i] for p in points) - max(p[i] for p in source)) <= 0.05
    assert -5.6 < min(p[0] for p in points) < -5.4 and 2.3 < max(p[0] for p in points) < 2.5
    assert 9.3 < min(p[1] for p in points) < 9.5 and 15.0 < max(p[1] for p in points) < 15.2
    assert all(len(str(c).split(".")[-1]) <= 3 for p in points for c in p)
    assert len(points) < len(source)


def test_contour_versionne_est_valide():
    """Le fichier versionné (copié dans l'image Docker) existe et reste léger."""
    assert SORTIE.exists() and SORTIE.stat().st_size < 60_000
    geo = json.loads(SORTIE.read_text(encoding="utf-8"))
    points = _points(geo)
    assert len(points) > 100
    # emprise du pays (indépendante de data/raw) : longitudes -5,5 à 2,4, latitudes 9,4 à 15,1 (à 0,05 degré près)
    assert abs(min(p[0] for p in points) + 5.52) <= 0.05 and abs(max(p[0] for p in points) - 2.41) <= 0.05
    assert abs(min(p[1] for p in points) - 9.40) <= 0.05 and abs(max(p[1] for p in points) - 15.08) <= 0.05


def test_la_note_utilise_le_contour_reel():
    contour = pdf._contour()
    assert contour is not carte_svg.CONTOUR_REPLI
    svg = carte_svg.dessiner([], contour, [])
    chemin = re.search(r'<path d="([^"]+)"', svg).group(1)
    assert chemin.count("L") > 100  # le rectangle de repli n'en a que 4


def test_repli_rectangle_si_fichier_absent(monkeypatch, tmp_path):
    class Faux:
        racine_depot = tmp_path
    monkeypatch.setattr(pdf, "reglages", lambda: Faux)
    assert pdf._contour() is carte_svg.CONTOUR_REPLI
