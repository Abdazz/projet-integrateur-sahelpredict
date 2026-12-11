"""Publication calculée : enregistre les prévisions du modèle (h = 3 et h = 4) pour une origine.

Exécution : ``python -m taches.publier [AAAA-MM]`` (depuis plateforme/).
"""
import hashlib
import os
import subprocess
import sys
from datetime import datetime, timezone

import predire
from sqlalchemy.orm import Session

from sahelapi.affichage import dernier_mois_publie
from sahelapi.config import reglages
from sahelapi.confiance import NBSP
from sahelapi.modeles import Prevision, Publication


def _sha256(chemin) -> str:
    return hashlib.sha256(chemin.read_bytes()).hexdigest()


def _commit(racine) -> str | None:
    """Commit Git courant ; dans l'image Docker (pas de git), repli sur SAHELPREDICT_COMMIT.

    La valeur « inconnu » (défaut de la composition) est traitée comme absente.
    """
    try:
        return subprocess.run(
            ["git", "rev-parse", "--short", "HEAD"], cwd=racine, capture_output=True,
            text=True, check=True,
        ).stdout.strip()
    except (OSError, subprocess.CalledProcessError):
        valeur = os.environ.get("SAHELPREDICT_COMMIT", "").strip()
        return valeur[:40] if valeur and valeur != "inconnu" else None


def publier(bd: Session, mois_origine: str | None = None) -> int:
    """Crée une publication source « calcul » (méthode « modele ») et renvoie son identifiant.

    Lève ``predire.EntreeInvalide`` si l'origine est postérieure au dernier mois publié, ou
    antérieure au dernier mois chargé en base : les origines passées ne sont jamais recalculées
    (spec, section 12), sinon le lot final (origine 2026-07) deviendrait une « réunion ».
    """
    racine = reglages().racine_depot
    dernier_donnees = predire.dernier_mois_publie()
    origine = predire.mois_valide(mois_origine) if mois_origine else dernier_donnees
    if origine > dernier_donnees:
        raise predire.EntreeInvalide(
            f"Mois d'origine {origine} postérieur au dernier mois publié ({dernier_donnees})"
        )
    dernier_charge = dernier_mois_publie(bd) or dernier_donnees
    if origine < dernier_charge:
        raise predire.EntreeInvalide(
            f"Mois d'origine {origine} antérieur au dernier mois publié ({dernier_charge}){NBSP}: "
            "une origine passée n'est jamais recalculée (seules les prévisions archivées la représentent)."
        )
    tableaux = {h: predire.tableau(h=h, mois_origine=origine) for h in predire.HORIZONS}

    publication = Publication(
        publiee_le=datetime.now(timezone.utc), source="calcul", methode="modele",
        mois_origine=origine, version_modele=predire.fiche()["version"],
        commit=_commit(racine),
        empreinte_modele=_sha256(racine / "modeles" / "modele_h3.joblib"),
        empreinte_donnees=_sha256(racine / "data/processed/prix_cereales_mensuels.csv"),
        fichier_source=None,
    )
    bd.add(publication)
    bd.flush()
    for h, t in tableaux.items():
        for r in t.itertuples():
            bd.add(Prevision(
                publication_id=publication.id, market_id=int(r.market_id), cereale=r.cereale,
                horizon=int(h), mois_cible=r.mois_cible, dernier_prix=float(r.dernier_prix),
                prevision=float(r.prevision), borne_basse=float(r.borne_basse),
                borne_haute=float(r.borne_haute), variation_prevue=float(r.variation_prevue),
                alerte=bool(r.alerte), naive_corrigee=float(r.naive_corrigee), naive=float(r.naive),
            ))
    bd.commit()
    return publication.id


if __name__ == "__main__":
    from sahelapi import db

    with db.SessionLocal() as session:
        try:
            print(publier(session, sys.argv[1] if len(sys.argv) > 1 else None))
        except predire.EntreeInvalide as erreur:
            sys.exit(f"Publication refusée{NBSP}: {erreur}")
