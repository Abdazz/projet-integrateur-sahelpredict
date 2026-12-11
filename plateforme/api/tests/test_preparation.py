"""Tâche 6 du lot 2 : préparation d'une publication en sous-processus (étapes 1 à 4).

Aucun test n'utilise le réseau : HDX est simulé par un ``ouvrir`` injecté, et les préparations
complètes partent d'un fichier fabriqué (``tests/fabrique_pam.py``).
"""
import hashlib
import os
import subprocess
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path
from urllib.error import HTTPError, URLError

import pandas as pd
import pytest
from sqlalchemy import func

from sahelapi import config
from sahelapi.confiance import NBSP
from sahelapi.config import reglages
from sahelapi.modeles import EntreeJournal, Prevision, Prix, Publication, Travail
from taches import preparer_publication, source_pam
from taches.preparer_publication import ErreurPreparation
from tests import fabrique_pam

UTC = timezone.utc


def sha256(chemin: Path) -> str:
    return hashlib.sha256(Path(chemin).read_bytes()).hexdigest()


def git_status_porcelain(*chemins: str) -> str:
    """``git status --porcelain -- <chemins>`` à la racine du dépôt."""
    return subprocess.run(["git", "status", "--porcelain", "--", *chemins], cwd=reglages().racine_depot,
                          capture_output=True, text=True, check=True).stdout


@pytest.fixture(autouse=True)
def dossier_travail(monkeypatch, tmp_path):
    """Dossier de travail dans ``tmp_path`` (hérité par le sous-processus) ; réglages relus."""
    dossier = tmp_path / "travail"
    monkeypatch.setenv("SAHELPREDICT_DOSSIER_TRAVAIL", str(dossier))
    config.reglages.cache_clear()
    yield dossier
    config.reglages.cache_clear()


class Processus:
    """Faux processus : ``lancer`` n'exécute rien dans les tests qui ne portent que sur le verrouillage."""

    def __init__(self):
        self.attendu = False

    def wait(self):
        self.attendu = True
        return 0


@pytest.fixture
def sans_sous_processus(monkeypatch):
    lances = []

    def demarrer(travail_id, dossier):
        lances.append((travail_id, dossier))
        return Processus()

    monkeypatch.setattr(preparer_publication, "_demarrer", demarrer)
    return lances


# --- Source du PAM ---

class Reponse:
    def __init__(self, contenu: bytes, status: int = 200):
        self.contenu, self.status = contenu, status

    def read(self):
        return self.contenu

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False


def test_hdx_injoignable(tmp_path):
    def ouvrir(url, timeout):
        raise URLError("timed out")

    with pytest.raises(source_pam.ErreurSource) as erreur:
        source_pam.telecharger(tmp_path, ouvrir=ouvrir)
    message = str(erreur.value)
    assert "déposez le fichier" in message
    assert message == (f"Le site HDX ne répond pas (timed out){NBSP}: réessayez plus tard ou déposez le fichier "
                       "du PAM téléchargé à la main.")
    assert list(tmp_path.iterdir()) == []


def test_hdx_statut_http_et_erreur_http(tmp_path):
    with pytest.raises(source_pam.ErreurSource, match="HTTP 503"):
        source_pam.telecharger(tmp_path, ouvrir=lambda url, timeout: Reponse(b"", status=503))

    def ouvrir(url, timeout):
        raise HTTPError(url, 404, "Not Found", {}, None)

    with pytest.raises(source_pam.ErreurSource, match="déposez le fichier"):
        source_pam.telecharger(tmp_path, ouvrir=ouvrir)


def test_hdx_telecharge_les_deux_fichiers(tmp_path):
    vus = []

    def ouvrir(url, timeout):
        vus.append((url, timeout))
        return Reponse(f"contenu de {url}".encode())

    empreintes = source_pam.telecharger(tmp_path, ouvrir=ouvrir, delai=7)
    assert sorted(empreintes) == ["wfp_food_prices_bfa.csv", "wfp_markets_bfa.csv"]
    for nom, empreinte in empreintes.items():
        assert empreinte == sha256(tmp_path / nom)
    assert all(t == 7 and u.startswith("https://data.humdata.org/") for u, t in vus)


def test_schema_inattendu(tmp_path):
    fichier = fabrique_pam.fabriquer(tmp_path / "pam.csv", colonnes_absentes=("pricetype",))
    with pytest.raises(source_pam.ErreurSource) as erreur:
        source_pam.verifier_schema(fichier)
    assert str(erreur.value) == f"Format du fichier du PAM inattendu{NBSP}: colonnes absentes{NBSP}: pricetype."
    source_pam.verifier_schema(fabrique_pam.fabriquer(tmp_path / "ok.csv"))


def test_fichier_vide_ou_illisible(tmp_path):
    vide = tmp_path / "vide.csv"
    vide.write_bytes(b"")
    binaire = tmp_path / "binaire.csv"
    binaire.write_bytes(b"\xff\xfe\x00\x81\x00")
    for chemin in (vide, binaire, tmp_path / "absent.csv"):
        with pytest.raises(source_pam.ErreurSource, match=r"^Fichier du PAM illisible\.$"):
            source_pam.verifier_schema(chemin)


def test_copier_fichier(tmp_path):
    source = fabrique_pam.fabriquer(tmp_path / "pam.csv", mois_en_plus=0)
    dossier = tmp_path / "d"
    dossier.mkdir()
    empreintes = source_pam.copier_fichier(source, dossier)
    assert empreintes == {"wfp_food_prices_bfa.csv": sha256(source)}
    assert sha256(dossier / "wfp_food_prices_bfa.csv") == sha256(source)


def test_fabrique_pam(tmp_path):
    df = pd.read_csv(fabrique_pam.fabriquer(tmp_path / "pam.csv", mois_en_plus=2, variation=0.1), dtype=str)
    assert list(df.columns) == list(source_pam.COLONNES_PAM)
    assert df.market_id.nunique() == 40
    assert df.date.max() == "2026-12-15" and set(df.date.str[8:]) == {"15"}
    assert "Ouagadougo (Sankaryare)" in set(df.market)
    nov = df[df.date == "2026-11-15"]
    assert len(nov) == 120
    # Prix ajouté = dernier prix connu x 1,1, arrondi à l'unité
    boromo = df[(df.market == "Boromo") & (df.commodity == "Millet")].sort_values("date")
    dernier = float(boromo[boromo.date == "2026-10-15"].price.iloc[0])
    assert float(boromo[boromo.date == "2026-11-15"].price.iloc[0]) == round(dernier * 1.1)
    revise = fabrique_pam.fabriquer(tmp_path / "r.csv", mois_en_plus=0,
                                    revisions={(3364, "mais", "2015-01"): 999.0})
    r = pd.read_csv(revise, dtype=str)
    ligne = r[(r.market_id == "3364") & (r.commodity == "Maize (white)") & (r.date == "2015-01-15")]
    assert float(ligne.price.iloc[0]) == 999.0


def test_fabrique_reproduit_data_processed(tmp_path):
    """Sans mois ajouté, le nettoyage du fichier fabriqué redonne exactement data/processed."""
    import nettoyage

    g, *_ = nettoyage.nettoyer(fabrique_pam.fabriquer(tmp_path / "pam.csv", mois_en_plus=0))
    reference = pd.read_csv(fabrique_pam.PREPARE, dtype={"mois": str})
    g[list(reference.columns)].to_csv(tmp_path / "prepare.csv", index=False)
    pd.testing.assert_frame_equal(pd.read_csv(tmp_path / "prepare.csv", dtype={"mois": str}), reference)


def test_fabrique_pam_ligne_de_commande():
    sortie = subprocess.run([sys.executable, "-m", "tests.fabrique_pam", "--mois-en-plus", "1"],
                            cwd=Path(__file__).resolve().parents[1], capture_output=True, text=True, check=True)
    lignes = sortie.stdout.splitlines()
    assert lignes[0] == ",".join(source_pam.COLONNES_PAM)
    assert sum(1 for x in lignes if x.startswith("2026-11-15,")) == 120


# --- Lancement et verrouillage ---

def test_lancer_n_importe_pas_predire():
    code = ("import sys, taches.preparer_publication; "
            "print('predire' in sys.modules, 'nettoyage' in sys.modules, 'variables' in sys.modules)")
    sortie = subprocess.run([sys.executable, "-c", code], cwd=reglages().racine_depot / "plateforme",
                            env={k: v for k, v in os.environ.items() if k != "PYTHONPATH"},
                            capture_output=True, text=True, check=True)
    assert sortie.stdout.split() == ["False", "False", "False"]


def test_etapes_initiales():
    etapes = preparer_publication.etapes_initiales()
    assert [e["code"] for e in etapes] == ["telechargement", "nettoyage", "controles", "calcul", "relecture",
                                           "publication"]
    assert all(e == {"code": e["code"], "statut": "a_faire", "message": None, "debut": None, "fin": None,
                     "resultat": None} for e in etapes)
    assert [preparer_publication.ETAPES[e["code"]] for e in etapes] == [
        "Télécharger les données du PAM", "Nettoyer", "Contrôler la qualité", "Calculer les prévisions",
        "Relecture par l'administrateur", "Publication"]


def test_lancer_cree_le_travail_et_son_dossier(bd, tmp_path, dossier_travail, sans_sous_processus):
    fichier = tmp_path / "depose.csv"
    fichier.write_text("date,price\n")
    t = preparer_publication.lancer(bd, auteur_id=None, fichier=fichier, attendre=False)
    assert (t.statut, t.source, t.type) == ("en_cours", "fichier", "preparation_publication")
    dossier = dossier_travail / str(t.id)
    assert sans_sous_processus == [(t.id, dossier)]
    assert (dossier / "source_fournie.csv").read_text() == "date,price\n"
    assert Path(reglages().racine_depot / t.dossier) == dossier
    bd.expire_all()
    assert bd.get(Travail, t.id).statut == "en_cours"


def test_une_seule_preparation(bd, sans_sous_processus):
    premier = preparer_publication.lancer(bd, auteur_id=None, fichier=None, attendre=False)
    assert premier.source == "hdx"
    with pytest.raises(ErreurPreparation, match=r"^Une préparation est déjà en cours\.$"):
        preparer_publication.lancer(bd, auteur_id=None, fichier=None, attendre=False)
    assert bd.query(Travail).count() == 1
    assert len(sans_sous_processus) == 1


def test_travail_en_cours_ancien_mais_vivant(bd, sans_sous_processus):
    """Plus de 60 s mais verrou tenu par un processus vivant : toujours en cours."""
    from sqlalchemy import text

    from sahelapi import db

    bd.add(Travail(type="preparation_publication", statut="en_cours", source="hdx",
                   etapes=preparer_publication.etapes_initiales(),
                   debut=datetime.now(UTC) - timedelta(minutes=5)))
    bd.commit()
    with db.moteur().connect() as autre:
        autre.execute(text("SELECT pg_advisory_lock(hashtext('sahelpredict:preparation'))"))
        try:
            with pytest.raises(ErreurPreparation, match="déjà en cours"):
                preparer_publication.lancer(bd, auteur_id=None, fichier=None, attendre=False)
        finally:
            autre.execute(text("SELECT pg_advisory_unlock(hashtext('sahelpredict:preparation'))"))
            autre.commit()
    assert sans_sous_processus == []


def test_travail_interrompu_libere(bd, sans_sous_processus):
    etapes = preparer_publication.etapes_initiales()
    etapes[0] |= {"statut": "ok"}
    etapes[1] |= {"statut": "en_cours"}
    ancien = Travail(type="preparation_publication", statut="en_cours", source="hdx", etapes=etapes,
                     debut=datetime.now(UTC) - timedelta(minutes=2))
    bd.add(ancien)
    bd.commit()
    nouveau = preparer_publication.lancer(bd, auteur_id=None, fichier=None, attendre=False)
    assert nouveau.id != ancien.id and nouveau.statut == "en_cours"
    bd.expire_all()
    ancien = bd.get(Travail, ancien.id)
    assert ancien.statut == "echec" and ancien.fin is not None
    assert ancien.etapes[1]["statut"] == "echec"
    assert ancien.etapes[1]["message"] == f"Préparation interrompue{NBSP}: le processus s'est arrêté."
    assert [e["statut"] for e in ancien.etapes[2:]] == ["a_faire"] * 4
    # Le verrou de préparation a été relâché : une autre session peut le prendre.
    from sqlalchemy import text

    from sahelapi import db
    with db.moteur().connect() as autre:
        assert autre.scalar(text("SELECT pg_try_advisory_lock(hashtext('sahelpredict:preparation'))"))
        autre.execute(text("SELECT pg_advisory_unlock(hashtext('sahelpredict:preparation'))"))
        autre.commit()


def test_brouillon_existant_bloque(bd, sans_sous_processus):
    bd.add(Publication(statut="brouillon", publiee_le=None, source="calcul", methode="modele", mois_origine="2026-11"))
    bd.commit()
    with pytest.raises(ErreurPreparation) as erreur:
        preparer_publication.lancer(bd, auteur_id=None, fichier=None, attendre=False)
    assert str(erreur.value) == (f"Un brouillon attend déjà sa relecture{NBSP}: publiez-le ou abandonnez-le.")
    assert bd.query(Travail).count() == 0 and sans_sous_processus == []


def test_fichier_introuvable(bd, tmp_path, dossier_travail, sans_sous_processus):
    with pytest.raises(ErreurPreparation, match="Fichier introuvable"):
        preparer_publication.lancer(bd, auteur_id=None, fichier=tmp_path / "absent.csv", attendre=False)
    assert bd.query(Travail).count() == 0 and sans_sous_processus == []
    assert not dossier_travail.exists() or list(dossier_travail.iterdir()) == []


# --- publier du lot 1 et creer_publication ---

def test_publier_du_lot1_inchange(bd):
    """``publier`` du lot 1 garde son comportement d'amorçage (les tests de ``test_taches_publication.py``
    et ``test_publier_refuse_une_origine_anterieure`` restent dans la suite) : publication publiée et datée,
    empreinte du CSV de data/processed ; ensuite, toute nouvelle publication passe par la préparation."""
    import predire
    from taches import charger_donnees, publier

    charger_donnees.charger(bd)
    pid = publier.publier(bd, "2026-10")
    pub = bd.get(Publication, pid)
    assert pub.statut == "publiee" and pub.publiee_le is not None and pub.auteur_id is None
    assert (pub.source, pub.methode, pub.fichier_source) == ("calcul", "modele", None)
    assert pub.empreinte_donnees == sha256(reglages().racine_depot / "data/processed/prix_cereales_mensuels.csv")
    assert pub.empreinte_modele == sha256(reglages().racine_depot / "modeles/modele_h3.joblib")
    with pytest.raises(predire.EntreeInvalide, match=r"déjà une publication calculée \(origine 2026-10\)"):
        publier.publier(bd, "2026-07")


def test_publier_refuse_une_origine_deja_publiee(bd):
    """``publier`` n'amorce qu'une base sans publication calculée : une seconde publication de la même
    origine (ou de toute autre) passerait sans relecture, contrôles, verrou ni journal."""
    import predire
    from taches import charger_donnees, publier

    charger_donnees.charger(bd)
    pid = publier.publier(bd, "2026-10")
    for origine in ("2026-10", None):
        with pytest.raises(predire.EntreeInvalide, match=r"preparer_publication"):
            publier.publier(bd, origine)
    assert [p.id for p in bd.query(Publication).filter_by(source="calcul")] == [pid]


def test_publier_refuse_si_une_publication_calculee_existe(bd):
    """Une publication calculée publiée, quelle que soit son origine, ferme ``publier``."""
    import predire
    from taches import charger_donnees, publier

    charger_donnees.charger(bd)
    publier.creer_publication(bd, "2026-10", statut="publiee",
                              chemin_donnees=reglages().racine_depot / "data/processed/prix_cereales_mensuels.csv")
    bd.query(Publication).update({"mois_origine": "2026-09"})
    bd.commit()
    with pytest.raises(predire.EntreeInvalide, match=r"déjà une publication calculée \(origine 2026-09\)"):
        publier.publier(bd, "2026-10")
    assert bd.query(Publication).count() == 1


def test_lancer_en_ligne_de_commande_journalise(bd, sans_sous_processus):
    t = preparer_publication.lancer(bd, auteur_id=None, fichier=None, attendre=False)
    bd.expire_all()
    (e,) = bd.query(EntreeJournal).filter_by(action="preparation_lancee").all()
    assert (e.acteur_id, e.cible, e.ip) == (None, f"travail:{t.id}", None)
    assert e.details == {"origine": "ligne_de_commande", "source": "hdx"}


def test_lancer_par_un_administrateur_journalise_sans_origine(bd, sans_sous_processus):
    from tests.conftest import creer_compte_actif

    admin = creer_compte_actif(bd, "admin@sp.org", role="administrateur")
    t = preparer_publication.lancer(bd, auteur_id=admin.id, fichier=None, attendre=False, ip="10.0.0.9")
    bd.expire_all()
    (e,) = bd.query(EntreeJournal).filter_by(action="preparation_lancee").all()
    assert (e.acteur_id, e.cible, e.ip, e.details) == (admin.id, f"travail:{t.id}", "10.0.0.9", {"source": "hdx"})


def test_lancer_refuse_ne_journalise_rien(bd, sans_sous_processus):
    preparer_publication.lancer(bd, auteur_id=None, fichier=None, attendre=False)
    with pytest.raises(ErreurPreparation):
        preparer_publication.lancer(bd, auteur_id=None, fichier=None, attendre=False)
    bd.expire_all()
    assert bd.query(EntreeJournal).filter_by(action="preparation_lancee").count() == 1


def test_creer_publication_brouillon_exige_un_mois_nouveau(bd, tmp_path):
    import predire
    from taches import charger_donnees, publier

    charger_donnees.charger(bd)
    chemin = reglages().racine_depot / "data/processed/prix_cereales_mensuels.csv"
    with pytest.raises(predire.EntreeInvalide) as erreur:
        publier.creer_publication(bd, "2026-10", statut="brouillon", chemin_donnees=chemin)
    assert str(erreur.value) == (f"Origine 2026-10 déjà publiée ou antérieure{NBSP}: une nouvelle préparation "
                                 "doit apporter un mois plus récent.")
    assert bd.query(Publication).count() == 0


# --- Préparations complètes (sous-processus réel) ---

@pytest.mark.lent
def test_preparation_complete_cree_un_brouillon(bd, base_archives, tmp_path):
    fichier = fabrique_pam.fabriquer(tmp_path / "pam.csv", mois_en_plus=1)
    t = preparer_publication.lancer(bd, auteur_id=None, fichier=fichier, attendre=True)
    bd.refresh(t)
    assert t.statut == "termine", t.etapes
    assert [e["statut"] for e in t.etapes] == ["ok", "ok", "ok", "ok", "en_cours", "a_faire"]
    pub = bd.get(Publication, t.publication_id)
    assert (pub.statut, pub.mois_origine, pub.publiee_le) == ("brouillon", "2026-11", None)
    prepare = Path(reglages().dossier_travail) / str(t.id) / "prix_cereales_mensuels.csv"
    assert pub.empreinte_donnees == sha256(prepare)
    assert pd.read_csv(prepare).market_id.nunique() == 40
    assert bd.query(Prevision).filter_by(publication_id=pub.id, horizon=3).count() > 0
    assert bd.query(Prevision).filter_by(publication_id=pub.id, horizon=4).count() > 0
    assert bd.query(func.max(Prix.mois)).scalar() == "2026-10"          # aucun prix chargé avant « Publier »
    assert git_status_porcelain("data", "modeles") == ""                 # aide : git status --porcelain -- data modeles
    # Compléments : colonnes du CSV préparé, rapport conservé, fin renseignée, cibles des prévisions
    attendues = pd.read_csv(reglages().racine_depot / "data/processed/prix_cereales_mensuels.csv", nrows=0).columns
    assert list(pd.read_csv(prepare, nrows=0).columns) == list(attendues)
    assert t.fin is not None and t.source == "fichier"
    assert t.etapes[0]["resultat"]["fichiers"]["wfp_food_prices_bfa.csv"] == sha256(fichier)
    assert t.etapes[2]["resultat"]["niveau"] in ("ok", "attention")
    assert [c["code"] for c in t.etapes[2]["resultat"]["controles"]] == [
        "nouveau_mois", "marches_retenus", "valeurs_figees", "sans_prix", "retard", "derive", "revisions",
        "selection_actuelle"]
    assert {p.mois_cible for p in bd.query(Prevision).filter_by(publication_id=pub.id, horizon=3)} == {"2027-02"}
    assert {p.mois_cible for p in bd.query(Prevision).filter_by(publication_id=pub.id, horizon=4)} == {"2027-03"}
    assert (prepare.parent / "journal.txt").exists()
    lignes = t.etapes[1]["resultat"]["lignes"]
    assert lignes > 1000 and t.etapes[1]["message"] == preparer_publication.message_nettoyage(lignes, 40, "2026-11")
    assert "\u202f" in t.etapes[1]["message"]  # séparateur des milliers


@pytest.mark.lent
def test_preparation_echoue_proprement(bd, base_archives, tmp_path):        # Review Focus n° 2
    fichier = fabrique_pam.fabriquer(tmp_path / "pam.csv", colonnes_absentes=("pricetype",))
    t = preparer_publication.lancer(bd, auteur_id=None, fichier=fichier, attendre=True)
    bd.refresh(t)
    assert t.statut == "echec" and t.etapes[0]["statut"] == "echec"
    assert "colonnes absentes" in t.etapes[0]["message"]
    assert t.fin is not None and [e["statut"] for e in t.etapes[1:]] == ["a_faire"] * 5
    assert bd.query(Publication).filter_by(statut="brouillon").count() == 0
    assert preparer_publication.lancer(bd, auteur_id=None, fichier=fabrique_pam.fabriquer(tmp_path / "ok.csv"), attendre=True).statut == "termine"


@pytest.mark.lent
def test_sans_mois_nouveau_bloquant(bd, base_archives, tmp_path):
    t = preparer_publication.lancer(bd, auteur_id=None, fichier=fabrique_pam.fabriquer(tmp_path / "p.csv", mois_en_plus=0), attendre=True)
    bd.refresh(t)
    assert t.statut == "echec" and t.etapes[2]["resultat"]["niveau"] == "bloquant"
    assert t.etapes[2]["statut"] == "echec"
    assert t.etapes[2]["message"] == f"Contrôles bloquants{NBSP}: Nouveau mois de données."
    assert bd.query(Publication).filter_by(statut="brouillon").count() == 0


@pytest.mark.lent
def test_ligne_de_commande(base_archives, tmp_path):
    fichier = fabrique_pam.fabriquer(tmp_path / "pam.csv", colonnes_absentes=("currency",))
    sortie = subprocess.run([sys.executable, "-m", "taches.preparer_publication", "--fichier", str(fichier)],
                            cwd=reglages().racine_depot / "plateforme", capture_output=True, text=True)
    assert sortie.returncode == 1, sortie.stderr
    assert "colonnes absentes" in sortie.stdout
    assert "Télécharger les données du PAM" in sortie.stdout
    aide = subprocess.run([sys.executable, "-m", "taches.preparer_publication", "--help"],
                          cwd=reglages().racine_depot / "plateforme", capture_output=True, text=True, check=True)
    assert "--fichier" in aide.stdout and "--executer" not in aide.stdout
