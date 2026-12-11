"""Source des prix du PAM pour une préparation de publication : téléchargement depuis HDX, fichier
déposé à la main, contrôle du format.

Les adresses sont celles de ``src/telecharger_donnees.py`` (importé sans exécuter ``main``). Les fichiers
sont écrits dans le dossier de travail reçu en paramètre, jamais dans ``data/raw``.
"""
import csv
import hashlib
import http.client
import shutil
import urllib.error
import urllib.request
from pathlib import Path

import telecharger_donnees  # src/ du dépôt (rendu importable par taches/__init__.py)

from sahelapi.confiance import NBSP

PRIX = "wfp_food_prices_bfa.csv"
MARCHES = "wfp_markets_bfa.csv"
FICHIERS_PAM = (PRIX, MARCHES)
COLONNES_PAM = ("date", "admin1", "admin2", "market", "market_id", "latitude", "longitude", "category",
                "commodity", "commodity_id", "unit", "priceflag", "pricetype", "currency", "price", "usdprice")


class ErreurSource(Exception):
    """Source du PAM inutilisable (HDX injoignable, fichier illisible ou de format inattendu)."""


def _sha256(chemin: Path) -> str:
    h = hashlib.sha256()
    with open(chemin, "rb") as f:
        for bloc in iter(lambda: f.read(1 << 20), b""):
            h.update(bloc)
    return h.hexdigest()


def _hdx_injoignable(cause) -> ErreurSource:
    return ErreurSource(f"Le site HDX ne répond pas ({cause}){NBSP}: réessayez plus tard ou déposez le fichier "
                        "du PAM téléchargé à la main.")


def telecharger(dossier: Path, ouvrir=urllib.request.urlopen, delai: int = 120) -> dict[str, str]:
    """Télécharge les deux fichiers du PAM dans ``dossier`` ; renvoie nom -> SHA-256.

    Toute erreur de réseau (``OSError``, dont ``URLError`` et ``HTTPError``) ou réponse HTTP autre que 200
    lève ``ErreurSource`` avec un message qui propose le dépôt du fichier à la main.
    """
    dossier = Path(dossier)
    empreintes = {}
    for nom in FICHIERS_PAM:
        try:
            with ouvrir(telecharger_donnees.FICHIERS[nom], timeout=delai) as reponse:
                statut = getattr(reponse, "status", 200)
                if statut != 200:
                    raise _hdx_injoignable(f"HTTP {statut}")
                contenu = reponse.read()
        except ErreurSource:
            raise
        except urllib.error.HTTPError as e:
            raise _hdx_injoignable(f"HTTP {e.code}") from e
        except urllib.error.URLError as e:
            raise _hdx_injoignable(e.reason) from e
        except (OSError, http.client.HTTPException) as e:
            raise _hdx_injoignable(e.__class__.__name__ if not str(e) else e) from e
        (dossier / nom).write_bytes(contenu)
        empreintes[nom] = hashlib.sha256(contenu).hexdigest()
    return empreintes


def copier_fichier(source: Path, dossier: Path) -> dict[str, str]:
    """Copie le fichier des prix du PAM déposé dans ``dossier`` ; renvoie nom -> SHA-256."""
    cible = Path(dossier) / PRIX
    try:
        shutil.copyfile(source, cible)
    except OSError as e:
        raise ErreurSource("Fichier du PAM illisible.") from e
    return {PRIX: _sha256(cible)}


def verifier_schema(chemin: Path) -> None:
    """Lit seulement l'en-tête ; lève ``ErreurSource`` si le fichier est vide, illisible ou incomplet."""
    try:
        with open(chemin, newline="", encoding="utf-8-sig") as f:
            entete = next(csv.reader(f), None)
    except (OSError, UnicodeDecodeError, csv.Error) as e:
        raise ErreurSource("Fichier du PAM illisible.") from e
    if not entete or not any(c.strip() for c in entete):
        raise ErreurSource("Fichier du PAM illisible.")
    presentes = {c.strip() for c in entete}
    absentes = [c for c in COLONNES_PAM if c not in presentes]
    if absentes:
        raise ErreurSource(f"Format du fichier du PAM inattendu{NBSP}: colonnes absentes{NBSP}: {', '.join(absentes)}.")
