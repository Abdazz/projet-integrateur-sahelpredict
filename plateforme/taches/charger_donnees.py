"""Chargement des marchés et des prix mensuels dans la base (idempotent).

Exécution : ``python -m taches.charger_donnees`` (depuis plateforme/api).
"""
import math
from datetime import datetime, timezone

import pandas as pd
from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from sahelapi import db
from sahelapi.config import reglages
from sahelapi.modeles import Marche, Prix

TAILLE_LOT = 2000


def _val(x):
    """Convertit NaN en None et les types numpy en types Python."""
    if x is None or (isinstance(x, float) and math.isnan(x)):
        return None
    return x.item() if hasattr(x, "item") else x


def _charger_marches(bd: Session) -> int:
    import predire  # src/ du dépôt (voir pytest.ini et PYTHONPATH)

    racine = reglages().racine_depot
    coords = pd.read_csv(racine / "data/processed/marches_retenus.csv")[
        ["market_id", "latitude", "longitude"]
    ]
    m = predire.marches().merge(coords, on="market_id", how="left")
    lignes = [
        {"market_id": int(r.market_id), "nom": r.marche, "region": r.region,
         "latitude": float(r.latitude), "longitude": float(r.longitude)}
        for r in m.itertuples()
    ]
    ins = insert(Marche)
    bd.execute(ins.on_conflict_do_update(
        index_elements=["market_id"],
        set_={c: ins.excluded[c] for c in ("nom", "region", "latitude", "longitude")},
    ), lignes)
    return len(lignes)


def _charger_prix(bd: Session) -> int:
    df = pd.read_csv(reglages().racine_depot / "data/processed/prix_cereales_mensuels.csv")
    maintenant = datetime.now(timezone.utc)
    existants = {
        (p.market_id, p.cereale, p.mois): p.prix
        for p in bd.execute(select(Prix.market_id, Prix.cereale, Prix.mois, Prix.prix))
    }
    lignes = []
    for r in df.itertuples():
        cle = (int(r.market_id), r.cereale, r.mois)
        prix = _val(r.prix)
        ligne = {
            "market_id": cle[0], "cereale": cle[1], "mois": cle[2],
            "prix_brut": _val(r.prix_brut), "prix": prix,
            "fige": bool(r.fige), "suspect": bool(r.suspect), "interpole": bool(r.interpole),
        }
        # charge_le : maintenant pour une ligne nouvelle ou dont le prix change, sinon inchangé.
        if cle not in existants or existants[cle] != prix:
            ligne["charge_le"] = maintenant
        lignes.append(ligne)
    for i in range(0, len(lignes), TAILLE_LOT):
        lot = lignes[i:i + TAILLE_LOT]
        # Deux formes de lot : avec ou sans charge_le (colonnes explicites pour chaque ligne).
        for avec in (True, False):
            sous = [x for x in lot if ("charge_le" in x) == avec]
            if not sous:
                continue
            ins = insert(Prix)
            champs = ["prix_brut", "prix", "fige", "suspect", "interpole"]
            if avec:
                champs.append("charge_le")
            bd.execute(ins.on_conflict_do_update(
                index_elements=["market_id", "cereale", "mois"],
                set_={c: ins.excluded[c] for c in champs},
            ), sous)
    return len(lignes)


def charger(bd: Session) -> dict[str, int]:
    """Charge marchés et prix ; renvoie le nombre de lignes traitées."""
    n = {"marches": _charger_marches(bd)}
    n["prix"] = _charger_prix(bd)
    bd.commit()
    return n


if __name__ == "__main__":
    with db.SessionLocal() as s:
        print(charger(s))
