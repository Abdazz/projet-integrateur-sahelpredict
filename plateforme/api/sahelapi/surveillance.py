"""Surveillance du modèle en service : les cinq indicateurs de ``docs/surveillance.md``.

``indicateurs`` est une fonction pure : elle lit les mois de suivi (``suivi.suivi``) et le rapport de
qualité de la dernière publication qui en a un. Les textes ``nom``, ``calcul``, ``seuil`` et ``action``
reprennent ceux du document, mis en typographie française (espace insécable avant « : ; % » et avant FCFA,
guillemets avec espaces insécables) ; le document lui-même n'est pas modifié.
"""
import re
from dataclasses import dataclass

from sqlalchemy import select
from sqlalchemy.orm import Session

from . import publications
from .confiance import NBSP
from .modeles import Publication
from .suivi import MoisSuivi

SEUIL_MAE = 30.0  # FCFA/kg : MAE glissante au-dessus de laquelle l'erreur du modèle est en alerte
MOIS_AVANTAGE = 3  # mois de suivi consécutifs, avantage positif : le modèle fait moins bien que la référence
COUVERTURE_MIN, COUVERTURE_MAX = 65.0, 95.0  # % : couverture de l'intervalle à 80 % hors de ces bornes = alerte
SEUIL_DERIVE = 10.0  # % de lignes d'un mois hors de l'intervalle d'apprentissage
RETARD_MAX = 5  # mois : retard de publication (horizon de la réunion) à partir duquel l'alerte est levée
FENETRE = 3  # mois de suivi pris en compte

LIBELLES_STATUT = {"ok": "Normal", "alerte": "Seuil franchi", "indisponible": "Pas encore mesurable"}
CONTROLES_QUALITE = ("valeurs_figees", "sans_prix", "retard")
_POURCENTAGE = re.compile(r"(\d+(?:,\d+)?)[  ]%")


def typographie(texte: str) -> str:
    """Typographie française : insécables avant « : ; % », avant FCFA et à l'intérieur des guillemets."""
    for signe in (":", ";", "%"):
        texte = texte.replace(f" {signe}", NBSP + signe)
    return texte.replace(" FCFA", NBSP + "FCFA").replace("« ", "«" + NBSP).replace(" »", NBSP + "»")


def _fr(x: float, decimales: int = 1) -> str:
    return f"{x:.{decimales}f}".replace(".", ",")


@dataclass
class Indicateur:
    code: str
    nom: str
    calcul: str
    seuil: str
    valeur: float | None
    valeur_texte: str
    statut: str  # ok | alerte | indisponible
    statut_libelle: str
    action: str


# Textes de docs/surveillance.md (espaces ordinaires ici, ``typographie`` les rend insécables).
TEXTES = {
    "erreur_modele": (
        "Erreur du modèle", "MAE glissante sur les 3 derniers mois de cibles publiés",
        "plus de 30 FCFA/kg (test 2025-2026 : 21,7 ; pire pli de validation : 33)",
        "analyse des erreurs par région et par céréale"),
    "avantage": (
        "Avantage sur la référence", "MAE du modèle moins MAE de la naïve corrigée, sur 3 mois",
        "positif 3 mois de suite",
        "le tableau de bord repasse sur la naïve corrigée (règle de décision du J6)"),
    "calibration": (
        "Calibration de l'intervalle", "part des prix dans l'intervalle à 80 % sur 3 mois",
        "moins de 65 % ou plus de 95 %", "recalcul des quantiles sur les erreurs récentes"),
    "qualite_donnees": (
        "Qualité des données",
        "valeurs répétées 4 mois ou plus, marchés sans prix depuis 2 mois, retard de publication",
        "toute nouvelle suite figée ; retard de 5 mois ou plus",
        "marché retiré de l'affichage ; message « données trop anciennes » (déjà automatique)"),
    "derive": (
        "Dérive des entrées", "part des variables hors de l'intervalle [1 % ; 99 %] de l'apprentissage",
        "plus de 10 % des lignes d'un mois", "examen manuel avant diffusion"),
}
AUCUN_MOIS = "Aucun mois de suivi"
AUCUN_RAPPORT = "Aucun rapport de qualité"


def _indicateur(code: str, valeur: float | None, valeur_texte: str | None, alerte: bool | None,
                indisponible: str) -> Indicateur:
    """``alerte`` nul : indisponible (``indisponible`` est alors le texte affiché)."""
    nom, calcul, seuil, action = (typographie(t) for t in TEXTES[code])
    statut = "indisponible" if alerte is None else "alerte" if alerte else "ok"
    return Indicateur(code, nom, calcul, seuil, valeur, typographie(indisponible if alerte is None else valeur_texte),
                      statut, LIBELLES_STATUT[statut], action)


def _derniers(mois: list[MoisSuivi]) -> list[MoisSuivi]:
    return sorted(mois, key=lambda m: m.mois_cible)[-FENETRE:]


def _nombre_de_mois(n: int) -> str:
    """Précision « (n mois) » quand la fenêtre n'est pas complète (moins de ``FENETRE`` mois de suivi)."""
    return "" if n >= FENETRE else f" ({n}{NBSP}mois)"


def _erreur_modele(mois: list[MoisSuivi]) -> Indicateur:
    maes = [m.mae_modele for m in _derniers(mois) if m.mae_modele is not None]
    if not maes:
        return _indicateur("erreur_modele", None, None, None, AUCUN_MOIS)
    valeur = round(sum(maes) / len(maes), 2)
    return _indicateur("erreur_modele", valeur, f"{_fr(valeur)} FCFA/kg{_nombre_de_mois(len(maes))}",
                       valeur > SEUIL_MAE, "")


def _avantage(mois: list[MoisSuivi]) -> Indicateur:
    avantages = [m.avantage for m in _derniers(mois) if m.avantage is not None]
    if len(avantages) < MOIS_AVANTAGE:
        return _indicateur("avantage", None, None, None, f"Moins de {MOIS_AVANTAGE} mois de suivi")
    valeur = round(sum(avantages) / len(avantages), 2)
    return _indicateur("avantage", valeur, f"{valeur:+.1f} FCFA/kg".replace(".", ","), all(a > 0 for a in avantages), "")


def _calibration(mois: list[MoisSuivi]) -> Indicateur:
    # Pondération par les lignes bornées (base réelle de la couverture), pas par les cas comparés.
    mesures = [(m.couverture_pct, m.cas_bornes) for m in _derniers(mois)
               if m.couverture_pct is not None and m.cas_bornes > 0]
    if not mesures:
        return _indicateur("calibration", None, None, None, AUCUN_MOIS)
    valeur = round(sum(c * n for c, n in mesures) / sum(n for _, n in mesures), 1)
    return _indicateur("calibration", valeur, f"{_fr(valeur)} %{_nombre_de_mois(len(mesures))}",
                       valeur < COUVERTURE_MIN or valeur > COUVERTURE_MAX, "")


def _qualite(rapport: dict | None) -> Indicateur:
    """Reflète le dernier rapport (date de préparation de la dernière publication), pas la date de consultation.

    Le niveau « attention » du contrôle ``retard`` n'est atteint que pour un horizon d'au moins
    ``RETARD_MAX`` mois (``controles_qualite.HORIZON_BLOQUE``) : le niveau tient lieu du seuil.
    """
    if rapport is None:
        return _indicateur("qualite_donnees", None, None, None, AUCUN_RAPPORT)
    niveaux = {c["code"]: c["niveau"] for c in rapport.get("controles", [])}
    en_alerte = sum(niveaux.get(code, "ok") != "ok" for code in CONTROLES_QUALITE)
    texte = "Aucun contrôle à examiner" if en_alerte == 0 else (
        "1 contrôle à examiner" if en_alerte == 1 else f"{en_alerte} contrôles à examiner")
    return _indicateur("qualite_donnees", float(en_alerte), texte, en_alerte > 0, "")


def _derive(rapport: dict | None) -> Indicateur:
    if rapport is None:
        return _indicateur("derive", None, None, None, AUCUN_RAPPORT)
    controle = next((c for c in rapport.get("controles", []) if c["code"] == "derive"), None)
    valeur = controle.get("valeur") if controle else None
    if valeur is None and controle:
        # Repli pour les rapports enregistrés avant l'ajout du champ ``valeur`` : part lue dans le message.
        trouve = _POURCENTAGE.search(controle["message"])
        valeur = float(trouve.group(1).replace(",", ".")) if trouve else None
    if valeur is None:  # contrôle absent ou « dérive non évaluable »
        return _indicateur("derive", None, None, None, "Dérive non évaluable")
    return _indicateur("derive", valeur, f"{_fr(valeur)} %", valeur > SEUIL_DERIVE, "")


def indicateurs(mois: list[MoisSuivi], rapport: dict | None) -> list[Indicateur]:
    """Les cinq indicateurs, dans l'ordre du document (fonction pure)."""
    return [_erreur_modele(mois), _avantage(mois), _calibration(mois), _qualite(rapport), _derive(rapport)]


def dernier_rapport(bd: Session) -> tuple[int | None, dict | None]:
    """(identifiant, rapport de qualité) de la dernière publication publiée dont le travail en a un."""
    for publication in bd.execute(select(Publication).where(Publication.visible())
                                  .order_by(Publication.publiee_le.desc(), Publication.id.desc()).limit(24)).scalars():
        rapport = publications.rapport_de(publications.travail_de(bd, publication.id))
        if rapport is not None:
            return publication.id, rapport
    return None, None
