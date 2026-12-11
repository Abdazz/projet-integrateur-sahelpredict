"""Contrat OpenAPI, page Méthode et confidentialité de toutes les routes."""
import json
import re
from pathlib import Path

from sahelapi.app import creer_app
from conftest import connecter, creer_compte_actif

RACINE_API = Path(__file__).resolve().parent.parent
PUBLIQUES = {
    ("GET", "/api/v1/sante"),
    ("GET", "/api/v1/configuration"),
    ("POST", "/api/v1/auth/connexion"),
    ("POST", "/api/v1/auth/demande-acces"),
    ("POST", "/api/v1/auth/mot-de-passe-oublie"),
    ("POST", "/api/v1/auth/reinitialiser"),
    ("POST", "/api/v1/notifications/desabonnement"),
}
# La déconnexion est idempotente : sans session elle répond 204 sans rien révéler ni modifier.
SANS_EFFET_SANS_SESSION = {("POST", "/api/v1/auth/deconnexion"): 204}
PLACEHOLDERS = {"mois_reunion": "2026-12", "market_id": "1", "cereale": "mil", "compte_id": "1",
                "publication_id": "1", "travail_id": "1"}


def test_contrat_a_jour():
    """openapi.json (consommé par le client TypeScript) doit refléter l'application."""
    ecrit = json.loads((RACINE_API / "openapi.json").read_text(encoding="utf-8"))
    assert ecrit == creer_app().openapi(), "Régénérer : python -m sahelapi.openapi"


def test_contrat_deterministe():
    """Le fichier est stable : clés triées, indentation de 2, saut de ligne final."""
    texte = (RACINE_API / "openapi.json").read_text(encoding="utf-8")
    assert texte.endswith("}\n")
    assert texte == json.dumps(json.loads(texte), indent=2, sort_keys=True, ensure_ascii=False) + "\n"


def test_methode(client, bd):
    creer_compte_actif(bd, "ana@exemple.org")
    connecter(client, "ana@exemple.org")
    r = client.get("/api/v1/methode")
    assert r.status_code == 200
    corps = r.json()
    assert corps["modele"]["version"] == "1.0"
    assert corps["modele"]["date_entrainement"] == "2026-12-03"
    assert corps["performances"]["test"]["mae_h3"] == 21.67
    assert corps["alerte"]["seuils"] == {"h3": 0.055, "h4": 0.065}
    assert corps["intervalle_80"]["quantiles"]["h3"]["mil"]["0.1"] == -0.1776
    assert corps["sections"], "sections {titre, paragraphes[]} attendues"
    for s in corps["sections"]:
        assert s["titre"] and s["paragraphes"] and all(isinstance(p, str) for p in s["paragraphes"])
    texte = json.dumps(corps, ensure_ascii=False)
    assert "43,22" in texte and "42,81" in texte and "39,17" in texte
    assert "112 cas" in texte.replace(" ", " ")
    assert chr(0x2013) not in texte and chr(0x2014) not in texte


def test_methode_privee(client):
    assert client.get("/api/v1/methode").status_code == 401


def test_contenu_methode_sans_tiret_cadratin():
    contenu = (RACINE_API / "sahelapi" / "contenu" / "methode.json").read_text(encoding="utf-8")
    assert not re.search(f"[{chr(0x2013)}{chr(0x2014)}]", contenu)


def _routes_attendues_privees():
    """Chaque couple (méthode, chemin rempli) du contrat, hors routes publiques."""
    for chemin, operations in creer_app().openapi()["paths"].items():
        rempli = re.sub(r"\{(\w+)\}", lambda m: PLACEHOLDERS[m.group(1)], chemin)
        for methode in operations:
            if (methode.upper(), chemin) not in PUBLIQUES:
                yield methode.upper(), rempli


def test_toutes_les_routes_privees(client):
    """Sans session, toute route hors liste blanche répond 401 (jamais 200, 403 ou 404)."""
    verifiees = list(_routes_attendues_privees())
    assert len(verifiees) >= 20
    assert ("GET", "/api/v1/methode") in verifiees
    for methode, chemin in verifiees:
        r = client.request(methode, chemin)  # le client envoie l'Origin autorisé
        attendu = SANS_EFFET_SANS_SESSION.get((methode, chemin), 401)
        assert r.status_code == attendu, f"{methode} {chemin} -> {r.status_code}"


def test_initialiser_idempotent(bd):
    """Deux exécutions successives donnent le même état (aucun doublon)."""
    from sqlalchemy import func, select

    from sahelapi.modeles import Marche, Prevision, Publication
    from taches import initialiser

    def etat():
        return tuple(bd.scalar(select(func.count()).select_from(m)) for m in (Marche, Publication, Prevision))

    premier = initialiser.initialiser(bd)
    apres_un = etat()
    assert premier["publication_creee"] and apres_un[0] == 40 and apres_un[1] >= 3
    second = initialiser.initialiser(bd)
    assert second["publication_creee"] is None and second["archives_importees"] == 0
    assert etat() == apres_un
