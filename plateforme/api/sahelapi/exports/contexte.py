"""Données communes aux exports : exactement la grille affichée, la sélection du compte et les textes figés."""
import math
import re
from dataclasses import dataclass, field
from datetime import date
from decimal import ROUND_HALF_UP, Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from .. import affichage
from ..confiance import EtatConfiance
from ..modeles import Compte, Marche, Selection
from ..schemas import LignePrevision

CONTROLES = re.compile(r"[\x00-\x08\x0b-\x1f]")  # C0 sauf tabulation (\t) et retour à la ligne (\n)


def nettoyer(texte: str) -> str:
    """Retire les caractères de contrôle (invalides en XML, donc en Excel et en HTML)."""
    return CONTROLES.sub("", texte)


AVERTISSEMENT = "Aide à la décision : ne remplace ni l'avis de l'analyste ni les enquêtes de terrain."
SOURCE = "Source : PAM, Burkina Faso - Food Prices (HDX), licence CC BY-IGO"
AUCUNE_SELECTION = "Aucun marché sélectionné pour cette réunion"
AUCUNE_PREVISION = "Aucune prévision n'est affichée pour cette réunion : les derniers prix publiés datent de trop longtemps."
SANS_PREVISION = "pas de prévision"
NON_DISPONIBLE = "n. d."  # valeur non finie (NaN, infini) : non disponible
RISQUE = "risque de hausse"
SEUIL_STABLE = 2.0  # pourcentage : en dessous, la variation prévue est « stable » (échelle des données)

MOIS_FR = ("janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août", "septembre",
           "octobre", "novembre", "décembre")


def mois_en_clair(mois: str) -> str:
    """« 2026-12 » devient « décembre 2026 »."""
    annee, m = mois.split("-")
    return f"{MOIS_FR[int(m) - 1]} {annee}"


def de_mois(mois: str) -> str:
    """« de » élidé devant un mois commençant par une voyelle : « d'avril 2027 », « de janvier 2027 »."""
    clair = mois_en_clair(mois)
    return f"d'{clair}" if clair[0] in "aeiouéè" else f"de {clair}"


def nombre_fr(x: float | None, decimales: int = 0) -> str:
    """Nombre au format français : virgule décimale, espace insécable entre les milliers.

    Arrondi identique à celui du site (``formatNombre`` : ``Intl.NumberFormat``) : la valeur décimale la plus
    courte qui représente ``x`` (``repr``) est arrondie demi vers l'extérieur ; 170,5 donne 171, et non 170
    comme l'arrondi bancaire de ``round`` ou du format ``.0f``. ``None`` donne la chaîne vide ; une valeur non
    finie (NaN, +inf, -inf) donne « n. d. » (non disponible) au lieu d'une erreur.
    """
    if x is None:
        return ""
    if not math.isfinite(x):
        return NON_DISPONIBLE  # NaN, +inf, -inf : Decimal ne sait pas les arrondir
    arrondi = Decimal(repr(float(x))).quantize(Decimal(1).scaleb(-decimales), rounding=ROUND_HALF_UP)
    if arrondi == 0:
        arrondi = abs(arrondi)  # jamais « -0 »
    return f"{arrondi:,.{decimales}f}".replace(",", "\u00a0").replace(".", ",")


def variation_fr(x: float | None) -> str:
    """Variation en pourcentage avec signe explicite, espace insécable avant « % » ; comme ``formatPct`` du
    site, aucun signe quand la valeur arrondie à une décimale est nulle. Valeur non finie : « n. d. »."""
    if x is None:
        return ""
    if not math.isfinite(x):
        return NON_DISPONIBLE  # ni signe ni « % » autour d'une valeur non disponible
    texte = nombre_fr(abs(x), 1)
    signe = "" if texte == "0,0" else ("+" if x > 0 else "-")
    return f"{signe}{texte}\u00a0%"


def sens(l: LignePrevision) -> str:
    """Classe de l'échelle des données : baisse, stable, hausse ou alerte (jamais par la couleur seule)."""
    if l.alerte:
        return "alerte"
    v = l.variation_pct
    if v is None:
        return "aucune"
    if v < -SEUIL_STABLE:
        return "baisse"
    if v > SEUIL_STABLE:
        return "hausse"
    return "stable"


def symbole(l: LignePrevision) -> str:
    """Direction d'après le signe de la variation : ▲ au-dessus de +2 %, ▼ en dessous de -2 %, ● sinon.

    L'alerte ne commande que la couleur et le texte « risque de hausse », jamais la flèche.
    """
    v = l.variation_pct
    if v is None:
        return ""
    return "▲" if v > SEUIL_STABLE else "▼" if v < -SEUIL_STABLE else "●"


@dataclass
class Contexte:
    mois_reunion: str
    mois_cible: str
    mois_origine: str | None
    dernier_mois_publie: str | None
    horizon: int | None
    etat: EtatConfiance
    lignes: list[LignePrevision]            # grille complète affichée (vide si aucune prévision)
    choisies: list[LignePrevision]          # lignes de la sélection du compte, dans l'ordre de la grille
    notes: dict[tuple[int, str], str] = field(default_factory=dict)
    marches: list[Marche] = field(default_factory=list)
    edite_le: date = field(default_factory=date.today)

    @property
    def methode_affichee(self) -> str:
        return "naïve corrigée de la saisonnalité" if self.etat.grandeur == "reference" else "modèle SahelPredict"

    @property
    def regle_alerte(self) -> str | None:
        """« Risque de hausse : hausse prévue de plus de X % », seuil effectif de la grandeur affichée."""
        if self.etat.seuil_alerte_pct is None:
            return None
        return (f"Risque de hausse\u00a0: hausse prévue de plus de "
                f"{nombre_fr(self.etat.seuil_alerte_pct, 1)}\u00a0%")

    @property
    def sans_prevision_possible(self) -> bool:
        """Vrai quand aucune prévision n'est affichable (données trop anciennes)."""
        return self.etat.grandeur == "aucune"


def preparer(bd: Session, compte: Compte, mois_reunion: str) -> Contexte:
    """Même grille et mêmes règles de 404 que la réunion ; sélection du compte uniquement."""
    publication, h, etat, grille = affichage.grille_reunion(bd, mois_reunion, compte)
    dernier = affichage.dernier_mois_publie(bd)
    notes = {(m, c): nettoyer(n) for m, c, n in bd.execute(
        select(Selection.market_id, Selection.cereale, Selection.note)
        .where(Selection.compte_id == compte.id, Selection.mois_reunion == mois_reunion)).all()}
    if publication is None and dernier:
        h = affichage.horizon(mois_reunion, dernier)
    marches = list(bd.execute(select(Marche).order_by(Marche.region, Marche.nom)).scalars())
    return Contexte(
        mois_reunion=mois_reunion, mois_cible=affichage.mois_suivant(mois_reunion),
        mois_origine=publication.mois_origine if publication else dernier, dernier_mois_publie=dernier,
        horizon=h, etat=etat, lignes=grille, choisies=[l for l in grille if l.selectionnee],
        notes=notes, marches=marches)
