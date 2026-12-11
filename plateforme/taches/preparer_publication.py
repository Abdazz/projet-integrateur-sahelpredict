"""Préparation d'une publication mensuelle (étapes 1 à 4) dans un sous-processus.

1. Source : fichiers du PAM téléchargés depuis HDX, ou fichier déposé, puis contrôle du format.
2. Nettoyage (``nettoyage.nettoyer``), restreint aux 40 marchés retenus ; CSV préparé écrit dans le
   dossier du travail.
3. Contrôles de qualité (``controles_qualite``) ; un contrôle bloquant arrête la préparation.
4. Prévisions h = 3 et h = 4 calculées par ``predire`` sur le CSV préparé, enregistrées dans une
   publication ``brouillon``. Les étapes 5 (relecture) et 6 (publication) se font dans l'interface.

``lancer`` (appelé par l'API ou par la ligne de commande) crée le travail et son dossier
``dossier_travail/<id>/``, puis lance ``python -m taches.preparer_publication --executer <id>`` avec
``SAHELPREDICT_PREPARE`` pointant vers le CSV préparé de ce dossier : ``predire`` y est importé neuf, avec
ses caches. Ce module n'importe donc ni ``predire`` ni ``nettoyage`` à son chargement. Rien n'est écrit
hors du dossier du travail ; les prix ne sont chargés en base qu'au clic « Publier ».

Ligne de commande (depuis plateforme/) : ``python -m taches.preparer_publication [--fichier CHEMIN]``.
"""
import argparse
import json
import os
import shutil
import subprocess
import sys
import threading
import traceback
from datetime import date, datetime, timezone
from pathlib import Path
from unittest import mock

from sqlalchemy import func, select, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from sahelapi import db
from sahelapi.audit import journaliser
from sahelapi.config import reglages
from sahelapi.confiance import NBSP, entier_fr
from sahelapi.gestion_comptes import ORIGINE_CLI
from sahelapi.libelles import ETAPES, NIVEAUX_CONTROLE, STATUTS_ETAPE
from sahelapi.modeles import Publication, Travail

from . import source_pam

TYPE = "preparation_publication"
VERROU_LANCEMENT = "sahelpredict:lancement"
VERROU_PREPARATION = "sahelpredict:preparation"
DELAI_DEMARRAGE = 60          # secondes : au-delà, un travail « en_cours » sans processus est interrompu
CSV_PREPARE = "prix_cereales_mensuels.csv"
SOURCE_FOURNIE = "source_fournie.csv"
JOURNAL = "journal.txt"

MSG_BROUILLON = f"Un brouillon attend déjà sa relecture{NBSP}: publiez-le ou abandonnez-le."
MSG_EN_COURS = "Une préparation est déjà en cours."
MSG_INTERROMPU = f"Préparation interrompue{NBSP}: le processus s'est arrêté."


class ErreurPreparation(Exception):
    """Préparation refusée ou arrêtée pour une raison expliquée à l'administrateur."""


def etapes_initiales() -> list[dict]:
    return [{"code": code, "statut": "a_faire", "message": None, "debut": None, "fin": None, "resultat": None}
            for code in ETAPES]


def _maintenant() -> datetime:
    return datetime.now(timezone.utc)


def _relatif(dossier: Path) -> str:
    """Chemin enregistré dans ``travaux.dossier`` : relatif à la racine du dépôt si possible."""
    try:
        return str(dossier.relative_to(reglages().racine_depot))
    except ValueError:
        return str(dossier)


def dossier_du_travail(travail: Travail) -> Path:
    return reglages().racine_depot / travail.dossier  # un chemin absolu l'emporte sur la racine


def _modifier_etape(travail: Travail, code: str, **champs) -> None:
    # Nouvelle liste : la colonne JSONB n'est pas suivie en profondeur par l'ORM.
    travail.etapes = [{**e, **champs} if e["code"] == code else dict(e) for e in travail.etapes]


def _etape(travail: Travail, code: str) -> dict:
    return next(e for e in travail.etapes if e["code"] == code)


def _json(valeur):
    """Résultat d'étape sérialisable en JSON : tableaux et scalaires numpy convertis (``tolist`` d'abord :
    ``item`` échoue sur un tableau de plus d'un élément), ensembles en listes triées, sinon texte."""
    def convertir(x):
        if isinstance(x, (set, frozenset)):
            try:
                return sorted(x)
            except TypeError:
                return sorted(x, key=str)
        if hasattr(x, "tolist"):
            return x.tolist()
        if hasattr(x, "item"):
            return x.item()
        return str(x)
    return json.loads(json.dumps(valeur, default=convertir))


def message_nettoyage(lignes: int, marches: int, dernier: str) -> str:
    """Message de l'étape « Nettoyer » (séparateur des milliers : espace fine insécable)."""
    return f"{entier_fr(lignes)} lignes préparées pour {marches} marchés, jusqu'à {dernier}."


# --- Lancement (processus de l'API ou de la ligne de commande) ---

def est_interrompu(bd: Session, travail: Travail) -> bool:
    """Vrai si ce travail « en_cours » n'a plus de processus vivant : commencé il y a plus de 60 s
    (horloge de la base) et verrou de session ``sahelpredict:preparation`` libre.

    Aucune donnée n'est modifiée. Le verrou est essayé sous sa forme de transaction : s'il est libre, il
    reste tenu jusqu'à la fin de la transaction de l'appelant (``lancer`` : un processus retardataire ne
    peut pas démarrer avant que le travail soit marqué interrompu ; la route de lecture annule sa
    transaction pour le relâcher). Règle unique, partagée par ``lancer`` et ``GET /admin/travaux/{id}``.
    """
    if travail.statut != "en_cours":
        return False
    ancien = bd.scalar(text("SELECT debut < now() - make_interval(secs => :s) FROM travaux WHERE id = :id"),
                       {"s": DELAI_DEMARRAGE, "id": travail.id})
    return bool(ancien) and bool(bd.scalar(text("SELECT pg_try_advisory_xact_lock(hashtext(:cle))"),
                                           {"cle": VERROU_PREPARATION}))


def etapes_interrompues(etapes: list[dict] | None, fin: str | None) -> list[dict]:
    """Étapes d'un travail interrompu (fonction pure) : l'étape en cours, ou la première à faire, échoue
    avec ``MSG_INTERROMPU`` ; les autres sont inchangées."""
    etapes = [dict(e) for e in (etapes or etapes_initiales())]
    code = next((e["code"] for e in etapes if e["statut"] == "en_cours"),
                next((e["code"] for e in etapes if e["statut"] == "a_faire"), etapes[0]["code"]))
    return [{**e, "statut": "echec", "message": MSG_INTERROMPU, "fin": fin} if e["code"] == code else e
            for e in etapes]


def _marquer_interrompu(travail: Travail) -> None:
    """Travail « en_cours » sans processus vivant : l'étape en cours (ou la première à faire) échoue."""
    travail.etapes = etapes_interrompues(travail.etapes, _maintenant().isoformat())
    travail.statut = "echec"
    travail.fin = _maintenant()


def _demarrer(travail_id: int, dossier: Path):
    """Lance le sous-processus de la préparation ; sorties dans ``<dossier>/journal.txt``."""
    env = dict(os.environ)
    env["SAHELPREDICT_PREPARE"] = str(dossier / CSV_PREPARE)
    env["SAHELPREDICT_DATABASE_URL"] = reglages().database_url  # même base que l'appelant
    with open(dossier / JOURNAL, "ab") as journal:
        return subprocess.Popen(
            [sys.executable, "-m", "taches.preparer_publication", "--executer", str(travail_id)],
            cwd=reglages().racine_depot / "plateforme", env=env, stdin=subprocess.DEVNULL,
            stdout=journal, stderr=subprocess.STDOUT, start_new_session=True,
        )


def lancer(bd: Session, *, auteur_id: int | None, fichier: Path | None, attendre: bool,
           ip: str | None = None) -> Travail:
    """Crée un travail de préparation et lance son sous-processus.

    Sous le verrou de transaction ``sahelpredict:lancement`` : refus si un brouillon attend sa relecture,
    ou si une préparation est en cours (un travail « en_cours » de plus de 60 s dont le verrou de session
    ``sahelpredict:preparation`` est libre est d'abord marqué interrompu). ``attendre`` : attend la fin du
    sous-processus et renvoie le travail relu ; sinon un fil démon récupère le processus à sa fin.

    L'entrée ``preparation_lancee`` du journal est validée dans la même transaction que le travail (seul
    point de journalisation, pour la route comme pour la ligne de commande) ; ``auteur_id=None`` désigne
    la ligne de commande (``details.origine``).
    """
    if fichier is not None:
        fichier = Path(fichier)
        if not fichier.is_file():
            raise ErreurPreparation(f"Fichier introuvable{NBSP}: {fichier}.")
    dossier = None
    try:
        bd.execute(text("SELECT pg_advisory_xact_lock(hashtext(:cle))"), {"cle": VERROU_LANCEMENT})
        if bd.scalar(select(func.count()).select_from(Publication).where(Publication.statut == "brouillon")):
            raise ErreurPreparation(MSG_BROUILLON)
        en_cours = bd.scalars(
            select(Travail).where(Travail.type == TYPE, Travail.statut == "en_cours").with_for_update()
        ).first()
        if en_cours is not None:
            # Verrou d'essai tenu jusqu'à la validation, avant le démarrage du nouveau processus.
            if not est_interrompu(bd, en_cours):
                raise ErreurPreparation(MSG_EN_COURS)
            _marquer_interrompu(en_cours)
            bd.flush()
        travail = Travail(type=TYPE, statut="en_cours", source="fichier" if fichier is not None else "hdx",
                          etapes=etapes_initiales(), cree_par=auteur_id)
        bd.add(travail)
        bd.flush()
        dossier = Path(reglages().dossier_travail) / str(travail.id)
        if dossier.exists():  # reste d'une base réinitialisée : ce numéro de travail n'existe plus
            shutil.rmtree(dossier)
        dossier.mkdir(parents=True)
        if fichier is not None:
            try:
                shutil.copyfile(fichier, dossier / SOURCE_FOURNIE)
            except OSError as e:
                raise ErreurPreparation(f"Fichier illisible{NBSP}: {fichier}.") from e
        travail.dossier = _relatif(dossier)
        journaliser(bd, "preparation_lancee", acteur_id=auteur_id, cible=f"travail:{travail.id}",
                    details={**(ORIGINE_CLI if auteur_id is None else {}), "source": travail.source}, ip=ip)
        bd.commit()
    except BaseException:
        bd.rollback()
        if dossier is not None and dossier.exists():
            shutil.rmtree(dossier, ignore_errors=True)
        raise

    try:
        processus = _demarrer(travail.id, dossier)
    except OSError as e:
        _modifier_etape(travail, "telechargement", statut="echec",
                        message=f"Impossible de lancer la préparation{NBSP}: {e}.", fin=_maintenant().isoformat())
        travail.statut, travail.fin = "echec", _maintenant()
        bd.commit()
        return travail
    if attendre:
        processus.wait()
        bd.refresh(travail)
    else:
        threading.Thread(target=processus.wait, daemon=True, name=f"preparation-{travail.id}").start()
    return travail


# --- Exécution (sous-processus) ---

def _commencer(bd: Session, travail: Travail, code: str) -> None:
    _modifier_etape(travail, code, statut="en_cours", debut=_maintenant().isoformat())
    bd.commit()


def _terminer(bd: Session, travail: Travail, code: str, message: str, resultat=None, statut: str = "ok") -> None:
    _modifier_etape(travail, code, statut=statut, message=message, fin=_maintenant().isoformat(),
                    resultat=_json(resultat))
    bd.commit()


def _message_attendu(erreur: Exception) -> str | None:
    """Message montré tel quel pour une erreur prévue ; ``None`` pour une erreur inattendue."""
    predire = sys.modules.get("predire")
    attendues = (source_pam.ErreurSource, ErreurPreparation) + ((predire.EntreeInvalide,) if predire else ())
    if isinstance(erreur, attendues):
        return str(erreur)
    if isinstance(erreur, IntegrityError) and "uq_publications_un_brouillon" in str(erreur.orig):
        return MSG_BROUILLON
    return None


def _etapes_source(bd: Session, travail: Travail, dossier: Path) -> None:
    _commencer(bd, travail, "telechargement")
    if travail.source == "fichier":
        fichiers = source_pam.copier_fichier(dossier / SOURCE_FOURNIE, dossier)
        message = "Fichier du PAM déposé."
    else:
        fichiers = source_pam.telecharger(dossier)
        message = "Fichiers du PAM téléchargés depuis HDX."
    source_pam.verifier_schema(dossier / source_pam.PRIX)
    _terminer(bd, travail, "telechargement", f"{message} Format conforme.",
              {"source": travail.source, "fichiers": fichiers})


def _etape_nettoyage(bd: Session, travail: Travail, dossier: Path):
    import nettoyage  # src/ : importé dans le sous-processus seulement
    import pandas as pd

    _commencer(bd, travail, "nettoyage")
    racine = reglages().racine_depot
    g, _, journal, _, _ = nettoyage.nettoyer(dossier / source_pam.PRIX)
    retenus = pd.read_csv(racine / "data/processed/marches_retenus.csv")
    colonnes = list(pd.read_csv(racine / "data/processed/prix_cereales_mensuels.csv", nrows=0).columns)
    prepare = g[g["market_id"].isin(retenus["market_id"])]
    if prepare.empty:
        raise ErreurPreparation("Aucun des marchés retenus ne figure dans les données nettoyées.")
    chemin = dossier / CSV_PREPARE
    prepare[colonnes].to_csv(chemin, index=False)
    journal.to_csv(dossier / "journal_nettoyage.csv", index=False)
    prepare = pd.read_csv(chemin, dtype={"mois": str})  # tel que predire le lira
    dernier = str(prepare["mois"].max())
    resultat = {"lignes": len(prepare), "marches": int(prepare["market_id"].nunique()), "dernier_mois": dernier,
                "empreinte": source_pam._sha256(chemin)}
    _terminer(bd, travail, "nettoyage", message_nettoyage(resultat["lignes"], resultat["marches"], dernier),
              resultat)
    return prepare, retenus, dernier


def _etape_controles(bd: Session, travail: Travail, dossier: Path, prepare, retenus, dernier: str,
                     aujourdhui: date) -> bool:
    """Renvoie faux si un contrôle est bloquant (étape et travail en échec)."""
    import nettoyage
    import pandas as pd
    import predire

    from sahelapi import affichage
    from sahelapi.modeles import Prix

    from . import controles_qualite as cq

    _commencer(bd, travail, "controles")
    existants = pd.DataFrame(
        bd.execute(select(Prix.market_id, Prix.cereale, Prix.mois, Prix.prix, Prix.fige)).all(),
        columns=["market_id", "cereale", "mois", "prix", "fige"])
    noms = {int(r.market_id): str(r.marche) for r in retenus.itertuples()}
    ids_retenus = set(int(i) for i in retenus["market_id"])
    # Sélection qu'on obtiendrait aujourd'hui : critères J1/J2 jusqu'au dernier mois des données.
    with mock.patch.object(nettoyage, "FIN_SELECTION", dernier):
        _, marches_aujourdhui, *_ = nettoyage.nettoyer(dossier / source_pam.PRIX)
    m3 = predire.modele(3)
    rapport = cq.rapport([
        cq.nouveau_mois(prepare, affichage.dernier_mois_publie(bd)),
        cq.marches_retenus(set(int(i) for i in prepare["market_id"].unique()), ids_retenus, noms),
        cq.valeurs_figees(prepare, existants),
        cq.sans_prix(prepare),
        cq.retard(dernier, aujourdhui),
        cq.derive(predire.table_variables(3), list(m3["variables"]), dernier, m3["fin_apprentissage"], 3),
        cq.revisions(prepare, existants),
        cq.selection_actuelle(ids_retenus, set(int(i) for i in marches_aujourdhui["market_id"]), noms),
    ])
    if rapport["niveau"] == "bloquant":
        libelles = ", ".join(c["libelle"] for c in rapport["controles"] if c["niveau"] == "bloquant")
        _modifier_etape(travail, "controles", statut="echec", message=f"Contrôles bloquants{NBSP}: {libelles}.",
                        fin=_maintenant().isoformat(), resultat=_json(rapport))
        travail.statut, travail.fin = "echec", _maintenant()
        bd.commit()
        return False
    _terminer(bd, travail, "controles", f"Rapport de qualité{NBSP}: {NIVEAUX_CONTROLE[rapport['niveau']]}.", rapport)
    return True


def _etape_calcul(bd: Session, travail: Travail, dossier: Path, dernier: str) -> None:
    from sahelapi.modeles import Prevision

    from . import publier

    _commencer(bd, travail, "calcul")
    pid = publier.creer_publication(bd, dernier, statut="brouillon", chemin_donnees=dossier / CSV_PREPARE,
                                    auteur_id=travail.cree_par, valider=False)
    compte = dict(bd.execute(select(Prevision.horizon, func.count()).where(Prevision.publication_id == pid)
                             .group_by(Prevision.horizon)).all())
    maintenant = _maintenant().isoformat()
    _modifier_etape(travail, "calcul", statut="ok", fin=maintenant,
                    message=f"Brouillon n° {pid} d'origine {dernier} enregistré.",
                    resultat={"publication_id": pid, "previsions_h3": compte.get(3, 0),
                              "previsions_h4": compte.get(4, 0)})
    _modifier_etape(travail, "relecture", statut="en_cours", debut=maintenant,
                    message="En attente de la relecture par un administrateur.")
    travail.statut, travail.fin, travail.publication_id = "termine", _maintenant(), pid
    bd.commit()  # brouillon et fin du travail validés ensemble


def _executer(bd: Session, travail: Travail, aujourdhui: date) -> None:
    dossier = dossier_du_travail(travail)
    prepare_attendu = os.environ.get("SAHELPREDICT_PREPARE")
    code = "telechargement"
    try:
        if not prepare_attendu or Path(prepare_attendu).resolve() != (dossier / CSV_PREPARE).resolve():
            # Sans cette variable, predire lirait data/processed : prévisions fausses pour le brouillon.
            raise RuntimeError(f"SAHELPREDICT_PREPARE doit valoir {dossier / CSV_PREPARE} (reçu {prepare_attendu!r})")
        _etapes_source(bd, travail, dossier)
        code = "nettoyage"
        prepare, retenus, dernier = _etape_nettoyage(bd, travail, dossier)
        code = "controles"
        if not _etape_controles(bd, travail, dossier, prepare, retenus, dernier, aujourdhui):
            return
        code = "calcul"
        _etape_calcul(bd, travail, dossier, dernier)
    except Exception as erreur:  # noqa: BLE001 : toute erreur termine proprement le travail
        bd.rollback()
        traceback.print_exc()
        message = _message_attendu(erreur) or f"Erreur inattendue{NBSP}: voir journal.txt du travail {travail.id}."
        _modifier_etape(travail, code, statut="echec", message=message, fin=_maintenant().isoformat())
        travail.statut, travail.fin = "echec", _maintenant()
        bd.commit()


def executer(travail_id: int, aujourdhui: date | None = None) -> None:
    """Exécute les étapes 1 à 4 du travail (dans le sous-processus), sous le verrou de session
    ``sahelpredict:preparation`` (sa présence prouve à ``lancer`` que le processus est vivant)."""
    aujourdhui = aujourdhui or date.today()
    with db.moteur().connect() as verrou:
        verrou.execute(text("SELECT pg_advisory_lock(hashtext(:cle))"), {"cle": VERROU_PREPARATION})
        verrou.commit()  # le verrou de session survit à la transaction
        try:
            with db.SessionLocal() as bd:
                travail = bd.get(Travail, travail_id)
                if travail is None or travail.statut != "en_cours":
                    print(f"Travail {travail_id} absent ou déjà terminé{NBSP}: rien à faire.")
                    return
                _executer(bd, travail, aujourdhui)
        finally:
            verrou.execute(text("SELECT pg_advisory_unlock(hashtext(:cle))"), {"cle": VERROU_PREPARATION})
            verrou.commit()


# --- Ligne de commande ---

def _afficher(travail: Travail) -> None:
    print(f"Travail n° {travail.id} ({travail.source})")
    for e in travail.etapes:
        ligne = f"  {ETAPES[e['code']]}{NBSP}: {STATUTS_ETAPE.get(e['statut'], e['statut'])}"
        if e.get("message"):
            ligne += f". {e['message']}"
        print(ligne)
    if travail.publication_id:
        print(f"Brouillon n° {travail.publication_id} prêt pour la relecture.")


def main(argv=None) -> int:
    analyse = argparse.ArgumentParser(
        prog="python -m taches.preparer_publication",
        description="Prépare une publication mensuelle (téléchargement ou fichier du PAM, nettoyage, "
                    "contrôles de qualité, prévisions) et l'enregistre comme brouillon.")
    analyse.add_argument("--fichier", type=Path,
                         help="fichier des prix du PAM déjà téléchargé (sinon téléchargement depuis HDX)")
    analyse.add_argument("--executer", type=int, help=argparse.SUPPRESS)  # usage interne (sous-processus)
    a = analyse.parse_args(argv)
    if a.executer is not None:
        executer(a.executer)
        return 0
    with db.SessionLocal() as bd:
        try:
            travail = lancer(bd, auteur_id=None, fichier=a.fichier.resolve() if a.fichier else None, attendre=True)
        except ErreurPreparation as erreur:
            print(f"Préparation refusée{NBSP}: {erreur}", file=sys.stderr)
            return 1
        _afficher(travail)
        return 0 if travail.statut == "termine" else 1


if __name__ == "__main__":
    sys.exit(main())
