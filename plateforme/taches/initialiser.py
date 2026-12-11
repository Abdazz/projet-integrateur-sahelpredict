"""Initialisation complète de la base : migrations, données, archives et publication calculée.

Exécution : ``python -m taches.initialiser`` (depuis plateforme/). Idempotente : une seconde
exécution ne crée rien de nouveau (la publication calculée d'amorçage n'est créée que si la base
n'en contient aucune ; les suivantes passent par ``taches.preparer_publication``). Le rechargement
des prix de ``data/processed`` se fait en insertion seule (``charger_donnees.charger``) : il ne
modifie jamais un prix existant ni n'enregistre de révision, pour ne pas défaire les prix chargés
par une publication mensuelle.
"""
from pathlib import Path

import predire
from alembic import command
from alembic.config import Config
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from sahelapi import db
from sahelapi.modeles import Publication

from . import charger_donnees, importer_archives, publier

RACINE_API = Path(__file__).resolve().parents[1] / "api"


def migrer() -> None:
    """Applique les migrations Alembic (``alembic upgrade head``)."""
    cfg = Config(str(RACINE_API / "alembic.ini"))
    cfg.set_main_option("script_location", str(RACINE_API / "migrations"))
    command.upgrade(cfg, "head")


def initialiser(bd: Session) -> dict:
    """Charge les données puis publie ; renvoie un résumé des opérations."""
    migrer()
    charge = charger_donnees.charger(bd)
    archives = importer_archives.importer(bd)
    origine = predire.dernier_mois_publie()
    existante = bd.scalar(
        select(func.count()).select_from(Publication).where(
            Publication.source == "calcul", Publication.visible(),
        )
    )
    publication = None if existante else publier.publier(bd, origine)
    return {"marches": charge["marches"], "prix": charge["prix"], "archives_importees": len(archives),
            "origine": origine, "publication_creee": publication}


def main() -> None:
    with db.SessionLocal() as bd:
        r = initialiser(bd)
    print(f"Base initialisée : {r['marches']} marchés et {r['prix']} prix traités (insertions ou mises à jour).")
    print(f"Archives de prévisions importées : {r['archives_importees']} nouvelle(s) publication(s).")
    if r["publication_creee"]:
        print(f"Publication calculée créée pour l'origine {r['origine']} (n° {r['publication_creee']}).")
    else:
        print("Publication calculée déjà présente (les suivantes passent par taches.preparer_publication) : rien à faire.")


if __name__ == "__main__":
    main()
