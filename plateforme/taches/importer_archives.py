"""Import des prévisions prospectives archivées (idempotent).

Exécution : ``python -m taches.importer_archives`` (depuis plateforme/api).
"""
from datetime import datetime, time, timezone

import pandas as pd
from sqlalchemy import select
from sqlalchemy.orm import Session

from sahelapi import db
from sahelapi.config import reglages
from sahelapi.modeles import Marche, Prevision, Publication

FICHIER_MODELE = "reports/previsions_prospectives/previsions_j7_h3_2026-11_a_2027-01.csv"
FICHIER_NAIVE = "reports/previsions_prospectives/previsions_h3_2026-11_a_2027-01.csv"

# Graphie brute du PAM, harmonisée par le projet après la revue du J1.
ALIAS_MARCHES = {"ouagadougo (sankaryare)": "Ouagadougou (Sankaryare)"}

CEREALES = {"Millet": "mil", "Sorghum (white)": "sorgho", "Maize (white)": "mais"}


def _publiee_le(date: str) -> datetime:
    """12 h 00, heure de Ouagadougou (UTC+0), avec fuseau."""
    return datetime.combine(pd.Timestamp(date).date(), time(12, 0), tzinfo=timezone.utc)


def _ou_none(x):
    return None if pd.isna(x) else float(x)


def lignes_naive(df: pd.DataFrame, ids_par_nom: dict[str, int]) -> list[dict]:
    """Transforme l'archive naïve ; ValueError si un marché ou une céréale est inconnu."""
    lignes = []
    for r in df.itertuples():
        nom = r.marche.strip().lower()
        nom = ALIAS_MARCHES.get(nom, nom).lower()
        if nom not in ids_par_nom:
            raise ValueError(f"Marché inconnu dans l'archive naïve : {r.marche!r}")
        if r.cereale not in CEREALES:
            raise ValueError(f"Céréale inconnue dans l'archive naïve : {r.cereale!r}")
        lignes.append({
            "mois_origine": r.mois_origine, "date": r.date_enregistrement,
            "market_id": ids_par_nom[nom], "cereale": CEREALES[r.cereale],
            "horizon": int(r.horizon_mois), "mois_cible": r.mois_cible,
            "dernier_prix": float(r.prix_origine), "prevision": float(r.prevision_naive),
            "borne_basse": None, "borne_haute": None, "variation_prevue": None,
            "alerte": None, "naive_corrigee": None, "naive": float(r.prix_origine),
            "version_modele": None,
        })
    return lignes


def lignes_modele(df: pd.DataFrame) -> list[dict]:
    """Archive du modèle : champs repris tels quels (variation_prevue en fraction)."""
    lignes = []
    for r in df.itertuples():
        if r.cereale not in CEREALES.values():
            raise ValueError(f"Céréale inconnue dans l'archive du modèle : {r.cereale!r}")
        lignes.append({
            "mois_origine": r.mois_origine, "date": r.date_enregistrement,
            "market_id": int(r.market_id), "cereale": r.cereale,
            "horizon": int(r.horizon_mois), "mois_cible": r.mois_cible,
            "dernier_prix": float(r.dernier_prix), "prevision": float(r.prevision),
            "borne_basse": _ou_none(r.borne_basse), "borne_haute": _ou_none(r.borne_haute),
            "variation_prevue": _ou_none(r.variation_prevue),
            "alerte": str(r.alerte).strip().lower() == "true",
            "naive_corrigee": _ou_none(r.naive_corrigee), "naive": float(r.naive),
            "version_modele": str(r.version_modele),
        })
    return lignes


def _enregistrer(bd: Session, lignes: list[dict], methode: str, fichier: str) -> list[int]:
    deja = {
        o for (o,) in bd.execute(select(Publication.mois_origine).where(
            Publication.fichier_source == fichier))
    }
    crees = []
    for origine in sorted({x["mois_origine"] for x in lignes} - deja):
        groupe = [x for x in lignes if x["mois_origine"] == origine]
        pub = Publication(
            publiee_le=_publiee_le(groupe[0]["date"]), source="archive", methode=methode,
            mois_origine=origine, version_modele=groupe[0]["version_modele"],
            fichier_source=fichier,
        )
        bd.add(pub)
        bd.flush()
        bd.add_all(Prevision(
            publication_id=pub.id, market_id=x["market_id"], cereale=x["cereale"],
            horizon=x["horizon"], mois_cible=x["mois_cible"], dernier_prix=x["dernier_prix"],
            prevision=x["prevision"], borne_basse=x["borne_basse"], borne_haute=x["borne_haute"],
            variation_prevue=x["variation_prevue"], alerte=x["alerte"],
            naive_corrigee=x["naive_corrigee"], naive=x["naive"],
        ) for x in groupe)
        crees.append(pub.id)
    return crees


def importer(bd: Session) -> list[int]:
    """Importe les deux archives ; renvoie les identifiants des publications créées."""
    racine = reglages().racine_depot
    ids = {m.nom.lower(): m.market_id for m in bd.query(Marche)}
    if not ids:
        raise ValueError("Aucun marché en base : exécuter d'abord charger_donnees.")
    # Toutes les lignes sont validées avant la moindre écriture (pas d'import partiel).
    modele = lignes_modele(pd.read_csv(racine / FICHIER_MODELE))
    naive = lignes_naive(pd.read_csv(racine / FICHIER_NAIVE), ids)
    try:
        crees = _enregistrer(bd, modele, "modele", FICHIER_MODELE)
        crees += _enregistrer(bd, naive, "naive", FICHIER_NAIVE)
        bd.commit()
    except Exception:
        bd.rollback()
        raise
    return crees


if __name__ == "__main__":
    with db.SessionLocal() as s:
        print(importer(s))
