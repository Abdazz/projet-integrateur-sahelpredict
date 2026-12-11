"""Publication calculée : enregistre les prévisions du modèle (h = 3 et h = 4) pour une origine.

``publier`` n'amorce qu'une base sans publication calculée (usage de ``taches.initialiser``) : il
refuse toute origine déjà publiée et toute base qui contient déjà une publication calculée. La
publication mensuelle passe uniquement par ``taches.preparer_publication`` (interface ou ligne de
commande), qui seul assure relecture, contrôles de qualité, verrou et journal.

Exécution : ``python -m taches.publier [AAAA-MM]`` (depuis plateforme/).
"""
import hashlib
import os
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

import predire
from sqlalchemy import select
from sqlalchemy.orm import Session

from sahelapi.affichage import dernier_mois_publie
from sahelapi.config import reglages
from sahelapi.confiance import NBSP
from sahelapi.modeles import Prevision, Publication

MSG_PREPARATION = (
    "la publication mensuelle passe par «\u00a0python -m taches.preparer_publication\u00a0» (ou par l'interface)"
)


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


def creer_publication(bd: Session, origine: str, *, statut: str, chemin_donnees: Path,
                      auteur_id: int | None = None, valider: bool = True) -> int:
    """Calcule les prévisions h = 3 et h = 4 de ``origine`` avec ``predire`` et les enregistre dans une
    publication source « calcul » (méthode « modele ») ; renvoie son identifiant.

    ``statut`` : « publiee » (``publiee_le`` = maintenant, ``publier`` du lot 1) ou « brouillon »
    (``publiee_le`` nul ; exige une origine strictement postérieure au dernier mois publié en base).
    ``empreinte_donnees`` = SHA-256 de ``chemin_donnees`` (le CSV lu par ``predire``). Lève
    ``predire.EntreeInvalide`` si l'origine est refusée. ``valider=False`` laisse la transaction ouverte
    (l'appelant valide avec ses propres écritures).
    """
    if statut not in ("publiee", "brouillon"):
        raise ValueError(f"Statut de création inattendu{NBSP}: {statut!r}")
    origine = predire.mois_valide(origine)
    racine = reglages().racine_depot
    dernier_donnees = predire.dernier_mois_publie()
    if origine > dernier_donnees:
        raise predire.EntreeInvalide(
            f"Mois d'origine {origine} postérieur au dernier mois publié ({dernier_donnees})"
        )
    dernier_base = dernier_mois_publie(bd)
    if statut == "brouillon":
        if dernier_base is not None and origine <= dernier_base:
            raise predire.EntreeInvalide(
                f"Origine {origine} déjà publiée ou antérieure{NBSP}: une nouvelle préparation doit apporter "
                "un mois plus récent."
            )
    else:
        dernier_charge = dernier_base or dernier_donnees
        if origine < dernier_charge:
            raise predire.EntreeInvalide(
                f"Mois d'origine {origine} antérieur au dernier mois publié ({dernier_charge}){NBSP}: "
                "une origine passée n'est jamais recalculée (seules les prévisions archivées la représentent)."
            )
    tableaux = {h: predire.tableau(h=h, mois_origine=origine) for h in predire.HORIZONS}

    publication = Publication(
        statut=statut, auteur_id=auteur_id,
        publiee_le=datetime.now(timezone.utc) if statut == "publiee" else None,
        source="calcul", methode="modele",
        mois_origine=origine, version_modele=predire.fiche()["version"],
        commit=_commit(racine),
        empreinte_modele=_sha256(racine / "modeles" / "modele_h3.joblib"),
        empreinte_donnees=_sha256(Path(chemin_donnees)),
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
    if valider:
        bd.commit()
    else:
        bd.flush()
    return publication.id


def publier(bd: Session, mois_origine: str | None = None) -> int:
    """Amorce une base : crée la première publication publiée source « calcul » (méthode « modele ») et
    renvoie son identifiant.

    Lève ``predire.EntreeInvalide`` si l'origine est déjà publiée ou si la base contient déjà une
    publication calculée publiée (la suite passe par ``preparer_publication``), si l'origine est
    postérieure au dernier mois publié, ou antérieure au dernier mois chargé en base : les origines
    passées ne sont jamais recalculées (spec, section 12), sinon le lot final (origine 2026-07)
    deviendrait une « réunion ».
    """
    origine = predire.mois_valide(mois_origine) if mois_origine else predire.dernier_mois_publie()
    # Les archives importées (source « archive ») ne comptent pas : elles précèdent l'amorçage.
    calculees = set(bd.scalars(
        select(Publication.mois_origine).where(Publication.visible(), Publication.source == "calcul")
    ))
    if origine in calculees:
        raise predire.EntreeInvalide(f"Origine {origine} déjà publiée{NBSP}: {MSG_PREPARATION}.")
    if calculees:
        raise predire.EntreeInvalide(
            f"La base contient déjà une publication calculée (origine {max(calculees)}){NBSP}: "
            f"{MSG_PREPARATION}."
        )
    return creer_publication(bd, origine, statut="publiee",
                             chemin_donnees=reglages().racine_depot / "data/processed/prix_cereales_mensuels.csv")


if __name__ == "__main__":
    from sahelapi import db

    with db.SessionLocal() as session:
        try:
            print(publier(session, sys.argv[1] if len(sys.argv) > 1 else None))
        except predire.EntreeInvalide as erreur:
            sys.exit(f"Publication refusée{NBSP}: {erreur}")
