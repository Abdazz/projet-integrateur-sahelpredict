"""Suivi des prévisions archivées : erreurs, référence, couverture de l'intervalle et alertes.

Aucune requête de suivi n'est écrite ici : les mois, les publications et les lignes viennent de
``confiance`` (``arrivees_des_mois``, ``publication_suivie``, ``lignes_suivies``), qui applique la règle
unique de gel (publication strictement antérieure à la première arrivée des prix). Le suivi lit les
valeurs courantes des prix (P7) et compte les prix révisés depuis la première arrivée du mois.
"""
from dataclasses import dataclass, field
from datetime import datetime
from statistics import mean

from sqlalchemy import select
from sqlalchemy.orm import Session

from . import confiance, libelles
from .modeles import CEREALES, Publication, RevisionPrix

SEUIL_EVENEMENT = 0.20  # hausse réelle de plus de 20 % entre le dernier prix de l'origine et le prix réalisé
MESSAGE_VIDE = (
    f"Aucun mois de suivi pour l'instant{confiance.NBSP}: les prix de novembre 2026 sont attendus "
    "entre mi-décembre et fin janvier."
)
MESSAGE_LOT_FINAL = (
    f"Le contrôle unique d'octobre 2026 (lot final) n'entre pas dans ce suivi{confiance.NBSP}: voir la page Méthode."
)
LIEN_LOT_FINAL = "/methode#lot-final"


@dataclass
class Alertes:
    justes: int = 0
    manquees: int = 0
    fausses: int = 0


@dataclass
class Mesures:
    cas: int
    mae_modele: float | None
    mae_reference: float | None
    avantage: float | None
    couverture_pct: float | None
    alertes: Alertes = field(default_factory=Alertes)
    cas_bornes: int = 0  # lignes ayant les deux bornes (base de la couverture)


@dataclass
class MoisSuivi(Mesures):
    mois_cible: str = ""
    publication_id: int = 0
    mois_origine: str = ""
    publiee_le: datetime | None = None
    prix_revises: int = 0


@dataclass
class MesuresRegion(Mesures):
    region: str = ""
    region_libelle: str = ""


@dataclass
class MesuresCereale(Mesures):
    cereale: str = ""
    cereale_libelle: str = ""


@dataclass
class Suivi:
    horizon: int
    debut_suivi: str
    mois: list[MoisSuivi]
    par_region: list[MesuresRegion]
    par_cereale: list[MesuresCereale]
    cumul: Mesures | None
    message_vide: str | None
    message_lot_final: str = MESSAGE_LOT_FINAL
    lien_lot_final: str = LIEN_LOT_FINAL
    seuil_evenement_pct: int = round(SEUIL_EVENEMENT * 100)  # seuil de l'événement affiché par la page


def mesures(lignes: list[confiance.LigneSuivie]) -> Mesures:
    """Mesures d'un ensemble de lignes suivies (fonction pure).

    Erreurs : sur les lignes ayant une référence (comme le bandeau). Couverture : sur les lignes ayant
    des bornes, bornes incluses. Alertes : événement = ``realise / dernier_prix - 1 > SEUIL_EVENEMENT``
    (jamais sur un dernier prix nul) ; une alerte absente (``None``) compte pour « pas d'alerte ».
    """
    comparees = [l for l in lignes if l.naive_corrigee is not None]
    mae_m = mean(abs(l.prevision - l.realise) for l in comparees) if comparees else None
    mae_r = mean(abs(l.naive_corrigee - l.realise) for l in comparees) if comparees else None
    bornees = [l for l in lignes if l.borne_basse is not None and l.borne_haute is not None]
    couverture = (round(100 * sum(l.borne_basse <= l.realise <= l.borne_haute for l in bornees) / len(bornees), 1)
                  if bornees else None)
    alertes = Alertes()
    for l in lignes:
        evenement = l.dernier_prix > 0 and l.realise / l.dernier_prix - 1 > SEUIL_EVENEMENT
        if l.alerte and evenement:
            alertes.justes += 1
        elif evenement:
            alertes.manquees += 1
        elif l.alerte:
            alertes.fausses += 1
    return Mesures(
        cas=len(comparees),
        mae_modele=None if mae_m is None else round(mae_m, 2),
        mae_reference=None if mae_r is None else round(mae_r, 2),
        avantage=None if mae_m is None else round(mae_m - mae_r, 2),
        couverture_pct=couverture, alertes=alertes, cas_bornes=len(bornees))


def _prix_revises(bd: Session, mois: str, arrivee: datetime, lignes: list[confiance.LigneSuivie]) -> int:
    """Lignes du mois dont le prix a été révisé après la première arrivée du mois (``revisions_prix``)."""
    revisees = {(m, c) for m, c in bd.execute(
        select(RevisionPrix.market_id, RevisionPrix.cereale)
        .where(RevisionPrix.mois == mois, RevisionPrix.revise_le > arrivee)).all()}
    return sum((l.market_id, l.cereale) in revisees for l in lignes)


def suivi(bd: Session, horizon: int) -> Suivi:
    """Suivi à ``horizon`` : un mois cible par ligne, ventilations par région et par céréale, cumul."""
    mois_suivis: list[MoisSuivi] = []
    toutes: list[confiance.LigneSuivie] = []
    for mois, arrivee in confiance.arrivees_des_mois(bd):
        publication_id = confiance.publication_suivie(bd, mois, arrivee, horizon)
        if publication_id is None:
            continue
        lignes = confiance.lignes_suivies(bd, publication_id, mois, horizon)
        if not lignes:
            continue
        publication = bd.get(Publication, publication_id)
        m = mesures(lignes)
        mois_suivis.append(MoisSuivi(
            **{k: getattr(m, k) for k in ("cas", "mae_modele", "mae_reference", "avantage", "couverture_pct", "alertes", "cas_bornes")},
            mois_cible=mois, publication_id=publication_id, mois_origine=publication.mois_origine,
            publiee_le=publication.publiee_le, prix_revises=_prix_revises(bd, mois, arrivee, lignes)))
        toutes.extend(lignes)
    regions = sorted({l.region for l in toutes}, key=libelles.libelle_region)
    par_region = [MesuresRegion(**vars(mesures([l for l in toutes if l.region == r])), region=r,
                                region_libelle=libelles.libelle_region(r)) for r in regions]
    par_cereale = [MesuresCereale(**vars(mesures([l for l in toutes if l.cereale == c])), cereale=c,
                                  cereale_libelle=libelles.libelle_cereale(c))
                   for c in CEREALES if any(l.cereale == c for l in toutes)]
    return Suivi(horizon=horizon, debut_suivi=confiance.DEBUT_SUIVI, mois=mois_suivis, par_region=par_region,
                 par_cereale=par_cereale, cumul=mesures(toutes) if toutes else None,
                 message_vide=None if mois_suivis else MESSAGE_VIDE)
