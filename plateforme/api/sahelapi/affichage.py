"""Grille des prévisions affichées pour une réunion (règles d'affichage de la spec, section 7).

La grille est toujours complète : 40 marchés × 3 céréales. Une combinaison sans prévision reste dans la
liste, avec ``prevision`` nul et un motif d'absence. L'horizon suit la règle de ``src/predire.py`` :
réunion au mois M pour programmer M + 1, h = (M + 1) - dernier mois publié.
"""
import json
import math
from datetime import date
from statistics import mean

from fastapi import HTTPException
from sqlalchemy import case, func, select
from sqlalchemy.orm import Session

from . import confiance
from .config import reglages
from .modeles import CEREALES, Marche, Prevision, Prix, Publication, Selection
from .schemas import LignePrevision, Qualite

MOTIF_ABSENCE = f"Pas de prix récent{confiance.NBSP}: aucune prévision pour ce marché et cette céréale."
FENETRE_QUALITE = 24  # mois, jusqu'au dernier mois publié
CALIBRATION = "plateforme/donnees/reference_calibration.json"
FICHE_MODELE = "modeles/fiche_modele.json"


def indice_mois(mois: str) -> int:
    """Rang du mois (mois ordinal) pour calculer des écarts."""
    annee, m = mois.split("-")
    return int(annee) * 12 + int(m) - 1


def mois_depuis_indice(indice: int) -> str:
    return f"{indice // 12:04d}-{indice % 12 + 1:02d}"


def mois_suivant(mois: str) -> str:
    return mois_depuis_indice(indice_mois(mois) + 1)


def mois_reunion_courant() -> str:
    aujourdhui = date.today()
    return f"{aujourdhui.year:04d}-{aujourdhui.month:02d}"


def horizon(mois_reunion: str, dernier_mois_publie: str) -> int:
    """h = (M + 1) - dernier mois publié, même règle que ``predire.horizon_reunion`` (sans exception)."""
    return indice_mois(mois_suivant(mois_reunion)) - indice_mois(dernier_mois_publie)


def dernier_mois_publie(bd: Session) -> str | None:
    """Plus grand mois de ``prix`` ayant un prix non nul (``None`` si la table est vide)."""
    return bd.execute(select(func.max(Prix.mois)).where(Prix.prix.is_not(None))).scalar()


def lire_calibration() -> dict:
    """Calibration de la référence : le fichier JSON versionné est l'unique source de vérité."""
    return json.loads((reglages().racine_depot / CALIBRATION).read_text(encoding="utf-8"))


def lire_fiche_modele() -> dict:
    """Fiche du modèle (seuils d'alerte et intervalle du mode modèle), lue sans importer ``predire``."""
    return json.loads((reglages().racine_depot / FICHE_MODELE).read_text(encoding="utf-8"))


def publication_de_reunion(bd: Session, mois_reunion: str) -> Publication | None:
    """Dernière publication « modele » publiée (plus grand ``publiee_le``) dont une ligne vise M + 1."""
    return bd.execute(
        select(Publication)
        .join(Prevision, Prevision.publication_id == Publication.id)
        .where(Publication.methode == "modele", Prevision.mois_cible == mois_suivant(mois_reunion),
               Publication.visible())
        .order_by(Publication.publiee_le.desc(), Publication.id.desc()).limit(1)
    ).scalar_one_or_none()


def horizon_de_publication(publication: Publication, mois_reunion: str) -> int:
    """Horizon de la publication retenue : mois cible (M + 1) moins son mois d'origine."""
    return horizon(mois_reunion, publication.mois_origine)


def _arrondi(x: float | None) -> float | None:
    return None if x is None else round(x, 1)


def qualites(bd: Session, dernier: str) -> dict[tuple[int, str], Qualite]:
    """Valeurs figées, manquantes et suspectes sur les 24 mois jusqu'au dernier mois publié (1 requête)."""
    debut = mois_depuis_indice(indice_mois(dernier) - FENETRE_QUALITE + 1)
    lignes = bd.execute(
        select(
            Prix.market_id, Prix.cereale,
            func.sum(case((Prix.fige.is_(True), 1), else_=0)),
            func.sum(case((Prix.prix.is_(None), 1), else_=0)),
            func.sum(case((Prix.suspect.is_(True), 1), else_=0)),
        ).where(Prix.mois >= debut, Prix.mois <= dernier).group_by(Prix.market_id, Prix.cereale)
    ).all()
    return {(m, c): Qualite(figees_24m=int(f), manquants_24m=int(n), suspects_24m=int(s))
            for m, c, f, n, s in lignes}


def _ligne(marche: Marche, cereale: str, p: Prevision | None, h: int, mois_cible: str, origine: str,
           grandeur: str, calibration: dict, qualite: Qualite, selectionnee: bool) -> LignePrevision:
    base = dict(market_id=marche.market_id, marche=marche.nom, region=marche.region, cereale=cereale,
                mois_origine=origine, mois_cible=mois_cible, horizon=h, qualite=qualite,
                selectionnee=selectionnee)
    if p is None or (grandeur == "reference" and p.naive_corrigee is None):
        return LignePrevision(**base, dernier_prix=p.dernier_prix if p else None, prevision=None,
                              borne_basse=None, borne_haute=None, variation_pct=None, alerte=False,
                              reference=None, libelle_reference="naïve corrigée", motif_absence=MOTIF_ABSENCE)
    if grandeur == "reference":
        calib = calibration.get(f"h{h}") or calibration["h3"]
        q10, q90 = calib["quantiles"][cereale]
        prevision, reference = p.naive_corrigee, p.prevision
        basse, haute = prevision * math.exp(q10), prevision * math.exp(q90)
        # Dernier prix nul ou absent : pas de variation calculable, donc pas d'alerte (jamais d'erreur 500).
        alerte = bool(p.dernier_prix) and (prevision / p.dernier_prix - 1) > calib["seuil"]
        libelle = "modèle"
    else:
        prevision, reference = p.prevision, p.naive_corrigee
        basse, haute, alerte = p.borne_basse, p.borne_haute, bool(p.alerte)
        libelle = "naïve corrigée"
    # Variation recalculée depuis les prix : les archives conservent la fraction arrondie à 0,1.
    variation = 100 * (prevision / p.dernier_prix - 1) if p.dernier_prix else None
    return LignePrevision(**base, dernier_prix=p.dernier_prix, prevision=_arrondi(prevision),
                          borne_basse=_arrondi(basse), borne_haute=_arrondi(haute),
                          variation_pct=_arrondi(variation), alerte=alerte, reference=_arrondi(reference),
                          libelle_reference=libelle, motif_absence=None)


def lignes(bd: Session, mois_reunion: str, compte_id: int | None,
           etat: confiance.EtatConfiance | None = None) -> list[LignePrevision]:
    """Grille complète pour la réunion ; liste vide si aucune prévision n'est affichable."""
    dernier = dernier_mois_publie(bd)
    if dernier is None or horizon(mois_reunion, dernier) >= 5:
        return []
    publication = publication_de_reunion(bd, mois_reunion)
    if publication is None:
        return []
    h = horizon_de_publication(publication, mois_reunion)
    if etat is None:
        etat = confiance.etat_reunion(bd, h, avant=publication.publiee_le)
    choisies = set()
    if compte_id is not None:
        choisies = set(bd.execute(
            select(Selection.market_id, Selection.cereale)
            .where(Selection.compte_id == compte_id, Selection.mois_reunion == mois_reunion)
        ).all())
    return _grille(bd, publication, mois_suivant(mois_reunion), h, etat.grandeur, dernier, choisies)


def _reunion(bd: Session, mois_reunion: str):
    """(publication, horizon, état) de la réunion ; publication nulle si h ≥ 5 ou sans publication.

    Source unique de la règle du bandeau : mêmes règles pour la grille, les exports et l'administration.
    """
    dernier = dernier_mois_publie(bd)
    if dernier is None or horizon(mois_reunion, dernier) >= 5:
        return None, None, confiance.etat_reunion(bd, None)
    publication = publication_de_reunion(bd, mois_reunion)
    if publication is None:
        return None, horizon(mois_reunion, dernier), None
    h = horizon_de_publication(publication, mois_reunion)
    # Bandeau de la publication : seuls les mois de suivi connus à sa date comptent (spec, section 7).
    return publication, h, confiance.etat_reunion(bd, h, avant=publication.publiee_le)


def grille_reunion(bd: Session, mois_reunion: str, compte):
    """(publication, horizon, état, lignes) de la réunion ; publication nulle si h ≥ 5 ; 404 sans publication.

    Point d'entrée commun de la route de réunion et des exports : mêmes règles, même grille.
    """
    publication, h, etat = _reunion(bd, mois_reunion)
    if publication is None and etat is None:
        raise HTTPException(404, f"Aucune publication pour la réunion de {mois_reunion}")
    if publication is None:
        return None, None, etat, []
    return publication, h, etat, lignes(bd, mois_reunion, compte.id, etat)


def etat_reunion_courante(bd: Session) -> confiance.EtatConfiance | None:
    """État du bandeau de la réunion du mois courant.

    État « données trop anciennes » si aucun prix n'est publié ou si h ≥ 5 ; ``None`` seulement quand
    h ≤ 4 et qu'aucune publication ne couvre cette réunion.
    """
    return _reunion(bd, mois_reunion_courant())[2]


def lignes_apercu(bd: Session, publication: Publication, mois_reunion: str) -> list[LignePrevision]:
    """Lignes de la même publication à h = 4, visant M + 2 ; vide sans prévision à h = 4.

    Mêmes règles d'affichage que la grille de la réunion (grandeur affichée, mode référence calibré
    sur h = 4), appliquées à la publication déjà retenue pour la réunion.
    """
    dernier = dernier_mois_publie(bd)
    cible = mois_depuis_indice(indice_mois(mois_reunion) + 2)
    h = indice_mois(cible) - indice_mois(publication.mois_origine)
    if dernier is None or h != 4:
        return []
    etat = confiance.etat_reunion(bd, h, avant=publication.publiee_le)
    return _grille(bd, publication, cible, h, etat.grandeur, dernier, set(), horizon_prevision=h)


def grille_publication(bd: Session, publication: Publication, horizon: int) -> list[LignePrevision]:
    """Grille 40 × 3 d'une publication, quel que soit son statut (aperçu de l'administration).

    Mois cible ``mois_origine + horizon``, grandeur « modele » (prévision du modèle, son intervalle à 80 %
    et la référence, naïve corrigée) ; la qualité des lignes porte sur les prix déjà publiés (fenêtre de
    24 mois jusqu'au dernier mois publié en base). Vide si la publication n'a aucune prévision à cet horizon.
    """
    cible = mois_depuis_indice(indice_mois(publication.mois_origine) + horizon)
    return _grille(bd, publication, cible, horizon, "modele", dernier_mois_publie(bd), set(),
                   horizon_prevision=horizon)


def _grille(bd: Session, publication: Publication, cible: str, h: int, grandeur: str,
            dernier: str | None, choisies: set, horizon_prevision: int | None = None) -> list[LignePrevision]:
    """Grille 40 marchés × 3 céréales de ``publication`` pour le mois cible ``cible``, grandeur affichée
    ``grandeur`` (« modele », « reference » ou « aucune »)."""
    if grandeur == "aucune":
        return []
    requete = select(Prevision).where(Prevision.publication_id == publication.id, Prevision.mois_cible == cible)
    if horizon_prevision is not None:
        requete = requete.where(Prevision.horizon == horizon_prevision)
    previsions = {(p.market_id, p.cereale): p for p in bd.execute(requete).scalars()}
    if horizon_prevision is not None and not previsions:
        return []
    marches = bd.execute(select(Marche).order_by(Marche.region, Marche.nom)).scalars().all()
    qualite = qualites(bd, dernier) if dernier is not None else {}
    calibration = lire_calibration() if grandeur == "reference" else {}
    vide = Qualite(figees_24m=0, manquants_24m=0, suspects_24m=0)
    return [
        _ligne(m, c, previsions.get((m.market_id, c)), h, cible, publication.mois_origine, grandeur,
               calibration, qualite.get((m.market_id, c), vide), (m.market_id, c) in choisies)
        for m in marches for c in CEREALES
    ]


def chiffres(grille: list[LignePrevision]) -> dict:
    """Alertes, marchés suivis (au moins une prévision) et variation moyenne par céréale."""
    moyennes = {}
    for c in CEREALES:
        valeurs = [l.variation_pct for l in grille if l.cereale == c and l.variation_pct is not None]
        moyennes[c] = round(mean(valeurs), 1) if valeurs else None
    return {"alertes": sum(1 for l in grille if l.alerte),
            "marches_suivis": len({l.market_id for l in grille if l.prevision is not None}),
            "variation_moyenne_pct": moyennes}


def synthese(grille: list[LignePrevision]) -> list[dict]:
    """Une entrée par région et céréale ayant au moins une prévision, triée par région puis céréale."""
    groupes: dict[tuple[str, str], list[LignePrevision]] = {}
    for l in grille:
        if l.prevision is not None:
            groupes.setdefault((l.region, l.cereale), []).append(l)
    sortie = []
    for (region, cereale), ls in sorted(groupes.items()):
        valeurs = [l.variation_pct for l in ls if l.variation_pct is not None]
        sortie.append({
            "region": region, "cereale": cereale, "alertes": sum(1 for l in ls if l.alerte),
            "variation_moyenne_pct": round(mean(valeurs), 1) if valeurs else None,
            "marches_en_alerte": [l.marche for l in ls if l.alerte],
        })
    return sortie
