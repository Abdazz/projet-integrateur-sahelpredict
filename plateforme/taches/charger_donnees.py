"""Chargement des marchés et des prix mensuels dans la base (idempotent).

Le rechargement de ``data/processed`` (``charger``, appelé aussi par ``taches.initialiser``) se fait en
insertion seule : il n'ajoute que les clés absentes et n'écrase jamais un prix existant (aucune révision
enregistrée). Sinon, après une publication du lot 2 qui a chargé des prix plus récents ou révisés,
il les « réviserait » à l'envers. Seule la publication contrôlée (``fusionner_prix``, au clic « Publier »)
modifie un prix déjà chargé. Dès qu'une publication préparée (liée à un travail) a été publiée, le
rechargement ignore en outre les mois postérieurs au dernier mois publié : un mois nouveau n'entre en
base que par « Publier ».

Exécution : ``python -m taches.charger_donnees`` (depuis plateforme/).
"""
import math
from dataclasses import dataclass, field
from datetime import datetime, timezone

import pandas as pd
from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from sahelapi import db
from sahelapi.config import reglages
from sahelapi.modeles import Marche, Prix, Publication, RevisionPrix, Travail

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


def est_revision(ancien, nouveau) -> bool:
    """Règle de révision partagée : un prix déjà chargé (non nul) dont la valeur change.

    Un prix nul en base qui reçoit une valeur est un prix nouveau, pas une révision.
    """
    return ancien is not None and ancien != nouveau


@dataclass
class Revision:
    """Prix déjà chargé (non nul) dont la valeur change."""
    market_id: int
    cereale: str
    mois: str
    ancien: float | None
    nouveau: float | None


@dataclass
class Fusion:
    nouveaux: int  # lignes absentes, ou dont le prix passe de nul à non nul
    revises: list[Revision] = field(default_factory=list)
    inchanges: int = 0


def fusionner_prix(bd: Session, df: pd.DataFrame, maintenant: datetime) -> Fusion:
    """Fusionne un CSV préparé dans ``prix`` sans valider la transaction.

    Règle : ``charge_le = maintenant`` pour une ligne nouvelle ou dont le prix change, inchangé sinon
    (le bandeau de confiance s'appuie sur cette date : voir ``confiance.lignes_suivies``).
    """
    existants = {
        (p.market_id, p.cereale, p.mois): (p.prix, p.charge_le)
        for p in bd.execute(select(Prix.market_id, Prix.cereale, Prix.mois, Prix.prix, Prix.charge_le))
    }
    fusion = Fusion(nouveaux=0)
    lignes = []
    for r in df.itertuples():
        cle = (int(r.market_id), r.cereale, r.mois)
        prix = _val(r.prix)
        ligne = {
            "market_id": cle[0], "cereale": cle[1], "mois": cle[2],
            "prix_brut": _val(r.prix_brut), "prix": prix,
            "fige": bool(r.fige), "suspect": bool(r.suspect), "interpole": bool(r.interpole),
        }
        if cle not in existants:
            fusion.nouveaux += 1
            ligne["charge_le"] = maintenant
        elif existants[cle][0] != prix:
            ancien, ancien_charge_le = existants[cle]
            if not est_revision(ancien, prix):
                fusion.nouveaux += 1
            else:
                fusion.revises.append(Revision(cle[0], cle[1], cle[2], ancien, prix))
                # Historique ajouté avant l'écrasement de prix et charge_le (même transaction).
                bd.add(RevisionPrix(market_id=cle[0], cereale=cle[1], mois=cle[2], ancien_prix=ancien,
                                    ancien_charge_le=ancien_charge_le, nouveau_prix=prix, revise_le=maintenant))
            ligne["charge_le"] = maintenant
        else:
            fusion.inchanges += 1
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
    return fusion


def _limite_publiee(bd: Session) -> str | None:
    """Dernier mois publié si une publication préparée (liée à un travail) a été publiée, sinon ``None``.

    Après la première publication mensuelle, les prix d'un mois nouveau n'entrent en base que par
    « Publier » (relecture et contrôles) : le rechargement de data/processed ne doit pas les devancer.
    """
    preparee = bd.scalar(
        select(func.count()).select_from(Publication).join(Travail, Travail.publication_id == Publication.id)
        .where(Publication.visible())
    )
    if not preparee:
        return None
    return bd.scalar(select(func.max(Prix.mois)).where(Prix.prix.is_not(None)))


def _charger_prix(bd: Session) -> int:
    """Insertion seule : les clés (marché, céréale, mois) déjà en base sont laissées telles quelles. Dès
    qu'une publication préparée a été publiée, les mois postérieurs au dernier mois publié sont ignorés.
    Renvoie le nombre de lignes traitées."""
    df = pd.read_csv(reglages().racine_depot / "data/processed/prix_cereales_mensuels.csv", dtype={"mois": str})
    limite = _limite_publiee(bd)
    if limite is not None:
        df = df[df["mois"] <= limite]
    maintenant = datetime.now(timezone.utc)
    lignes = [
        {"market_id": int(r.market_id), "cereale": r.cereale, "mois": r.mois, "prix_brut": _val(r.prix_brut),
         "prix": _val(r.prix), "fige": bool(r.fige), "suspect": bool(r.suspect), "interpole": bool(r.interpole),
         "charge_le": maintenant}
        for r in df.itertuples()
    ]
    for i in range(0, len(lignes), TAILLE_LOT):
        bd.execute(insert(Prix).on_conflict_do_nothing(index_elements=["market_id", "cereale", "mois"]),
                   lignes[i:i + TAILLE_LOT])
    return len(lignes)


def charger(bd: Session) -> dict[str, int]:
    """Charge marchés et prix (prix en insertion seule : aucun prix existant n'est modifié) ; renvoie le
    nombre de lignes traitées."""
    n = {"marches": _charger_marches(bd)}
    n["prix"] = _charger_prix(bd)
    bd.commit()
    return n


if __name__ == "__main__":
    with db.SessionLocal() as s:
        print(charger(s))
