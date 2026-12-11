"""Documents PDF : note de réunion et liste des prévisions. Gabarits Jinja2 (échappement automatique) rendus par
WeasyPrint, A4 paysage, Noto Sans ; feuille de style et paragraphe de méthode communs (``commun.css``, ``methode.html``)."""
import base64
import json
from pathlib import Path

from jinja2 import Environment, FileSystemLoader, select_autoescape
from markupsafe import Markup
from sqlalchemy.orm import Session
from weasyprint import HTML

from ..config import reglages
from ..libelles import libelle_cereale, libelle_region
from ..modeles import Compte
from . import carte_svg
from .contexte import (
    AUCUNE_PREVISION, AUCUNE_SELECTION, AVERTISSEMENT, RISQUE, SANS_PREVISION, SOURCE, Contexte,
    mois_en_clair, nombre_fr, preparer, sens, symbole, variation_fr,
)

DOSSIER = Path(__file__).resolve().parent
GABARITS = DOSSIER / "gabarits"
CONTOUR_REEL = "plateforme/donnees/burkina.geojson"  # produit par taches/preparer_carte.py
_env = Environment(loader=FileSystemLoader(GABARITS), autoescape=select_autoescape(["html"]))


def _data_uri(contenu: bytes, mime: str) -> str:
    return f"data:{mime};base64,{base64.b64encode(contenu).decode('ascii')}"


def _contour() -> dict:
    """Contour réel du Burkina s'il est présent, sinon le rectangle de repli."""
    chemin = reglages().racine_depot / CONTOUR_REEL
    if chemin.exists():
        return json.loads(chemin.read_text(encoding="utf-8"))
    return carte_svg.CONTOUR_REPLI


def _ligne_vue(l, note: str) -> dict:
    """Ligne du tableau, déjà mise en forme (nombres français, ▲ ▼, textes figés)."""
    if l.prevision is None:
        return {"marche": l.marche, "region": libelle_region(l.region), "cereale": libelle_cereale(l.cereale), "classe": "aucune",
                "dernier_prix": nombre_fr(l.dernier_prix), "prevision": "", "intervalle": "", "variation": "",
                "symbole": "", "risque": "", "reference": "", "libelle_reference": "", "note": note,
                "observation": SANS_PREVISION, "motif": l.motif_absence or ""}
    return {"marche": l.marche, "region": libelle_region(l.region), "cereale": libelle_cereale(l.cereale), "classe": sens(l),
            "dernier_prix": nombre_fr(l.dernier_prix), "prevision": nombre_fr(l.prevision),
            "intervalle": f"{nombre_fr(l.borne_basse)} à {nombre_fr(l.borne_haute)}",
            "variation": variation_fr(l.variation_pct), "symbole": symbole(l),
            "risque": RISQUE if l.alerte else "", "reference": nombre_fr(l.reference),
            "libelle_reference": l.libelle_reference, "note": note, "observation": "", "motif": ""}


def _commun(ctx: Contexte) -> dict:
    """Variables communes aux deux documents : en-tête, bandeau de confiance, méthode, pied."""
    return dict(
        logo=_data_uri((GABARITS / "logo.svg").read_bytes(), "image/svg+xml"),
        mois_reunion=mois_en_clair(ctx.mois_reunion), mois_cible=mois_en_clair(ctx.mois_cible),
        mois_origine=mois_en_clair(ctx.mois_origine) if ctx.mois_origine else None,
        horizon=ctx.horizon, bandeau=ctx.etat.message, methode=ctx.methode_affichee,
        regle_alerte=ctx.regle_alerte, methode_intervalle=ctx.etat.methode_intervalle,
        sans_prevision_possible=ctx.sans_prevision_possible,
        aucune_selection=AUCUNE_SELECTION, aucune_prevision=AUCUNE_PREVISION,
        avertissement=AVERTISSEMENT, source=SOURCE, edite_le=ctx.edite_le.strftime("%d/%m/%Y"))


def _pdf(gabarit: str, **variables) -> bytes:
    html = _env.get_template(gabarit).render(**variables)
    return HTML(string=html, base_url=str(GABARITS)).write_pdf()


def note_reunion(bd: Session, compte: Compte, mois_reunion: str) -> bytes:
    """PDF de la note de réunion : la sélection du compte, telle qu'affichée à l'écran."""
    ctx: Contexte = preparer(bd, compte, mois_reunion)
    carte = carte_svg.dessiner(ctx.lignes, _contour(), ctx.marches)
    lignes = [_ligne_vue(l, ctx.notes.get((l.market_id, l.cereale), "")) for l in ctx.choisies]
    return _pdf("note.html", **_commun(ctx), carte=Markup(carte), lignes=lignes,
                alertes=sum(1 for l in ctx.choisies if l.alerte), nombre_choisies=len(ctx.choisies))


def liste(ctx: Contexte) -> bytes:
    """PDF de la liste complète du mois : la grille affichée (mêmes lignes, mêmes arrondis que l'écran)."""
    lignes = [_ligne_vue(l, "") for l in ctx.lignes]
    n = len(ctx.lignes)
    resume = f"{n} prévision affichée" if n == 1 else f"{n} prévisions affichées"
    return _pdf("liste.html", **_commun(ctx), lignes=lignes, resume_lignes=resume,
                alertes=sum(1 for l in ctx.lignes if l.alerte))
