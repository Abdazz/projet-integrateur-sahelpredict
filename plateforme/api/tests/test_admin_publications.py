"""Tâche 7 du lot 2 : API des publications (préparation, suivi des travaux, aperçu, Publier et Abandonner).

Comprend aussi les reliquats des relectures précédentes : journalisation de ``preparation_lancee`` après
``lancer``, dépôt de fichier par la route seule, ``est_interrompu`` partagé, dossier de travail relatif,
``_json``, séparateur des milliers, première arrivée d'un mois, rechargement en insertion seule.
"""
import hashlib
import threading
from datetime import datetime, timedelta, timezone
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
from fastapi import HTTPException
from sqlalchemy import func, select, text

from sahelapi import affichage, config, confiance, db, publications
from sahelapi.confiance import NBSP
from sahelapi.config import reglages
from sahelapi.modeles import EntreeJournal, Prevision, Prix, Publication, RevisionPrix, Travail
from taches import charger_donnees, preparer_publication
from taches.preparer_publication import ErreurPreparation
from tests.conftest import brouillon_synthetique, connecter, creer_compte_actif
from tests.test_exports import cellules

UTC = timezone.utc
URL = "/api/v1/admin"
NNBSP = " "


def _admin(client, bd, courriel="admin@sp.org"):
    compte = creer_compte_actif(bd, courriel, role="administrateur", nom="Adam Min")
    assert connecter(client, courriel).status_code == 200
    return compte


def entrees(bd, action):
    bd.expire_all()
    return list(bd.execute(select(EntreeJournal).where(EntreeJournal.action == action)).scalars())


@pytest.fixture
def admin(client, bd):
    return _admin(client, bd)


# --- Lancement d'une préparation ---

@pytest.fixture
def lancement_factice(monkeypatch):
    """Remplace ``preparer_publication.lancer`` : enregistre ses arguments et le contenu du fichier reçu."""
    appels = []

    def lancer(bd, *, auteur_id, fichier, attendre, ip=None):
        contenu = Path(fichier).read_bytes() if fichier is not None else None
        appels.append({"auteur_id": auteur_id, "fichier": fichier, "contenu": contenu, "attendre": attendre,
                       "ip": ip})
        travail = Travail(type="preparation_publication", statut="en_cours",
                          source="fichier" if fichier is not None else "hdx",
                          etapes=preparer_publication.etapes_initiales(), cree_par=auteur_id)
        bd.add(travail)
        bd.commit()
        return travail

    monkeypatch.setattr(preparer_publication, "lancer", lancer)
    return appels


def test_lancer_une_preparation(client, bd, admin, lancement_factice):
    r = client.post(f"{URL}/publications/preparations", files={"fichier": ("pam.csv", b"date,price\n1,2\n")})
    assert r.status_code == 202, r.text
    corps = r.json()
    assert corps["statut"] == "en_cours" and corps["statut_libelle"] == "En cours"
    assert corps["source"] == "fichier" and corps["cree_par_libelle"] == "Adam Min (admin@sp.org)"
    assert [e["code"] for e in corps["etapes"]] == list(preparer_publication.ETAPES)
    assert corps["etapes"][0] == {"code": "telechargement", "libelle": "Télécharger les données du PAM",
                                  "statut": "a_faire", "statut_libelle": "À faire", "message": None,
                                  "debut": None, "fin": None}
    assert corps["interrompu"] is False
    (appel,) = lancement_factice
    assert appel["auteur_id"] == admin.id and appel["attendre"] is False
    assert appel["contenu"] == b"date,price\n1,2\n"
    # Fichier temporaire propre à la route, supprimé après le lancement.
    assert appel["fichier"].is_absolute() and not appel["fichier"].exists()
    assert appel["auteur_id"] == admin.id and appel["ip"]  # lancer journalise lui-même (acteur, adresse)
    assert entrees(bd, "preparation_lancee") == []  # la route n'ajoute aucune entrée de son côté


def test_lancer_sans_fichier_telecharge_hdx(client, bd, admin, lancement_factice):
    r = client.post(f"{URL}/publications/preparations")
    assert r.status_code == 202, r.text
    assert lancement_factice[0]["fichier"] is None and r.json()["source"] == "hdx"


def test_lancer_par_la_route_journalise_une_seule_fois(client, bd, admin, monkeypatch, tmp_path):
    """Avec le vrai ``lancer`` (sous-processus remplacé) : une seule entrée, au nom de l'administrateur."""
    monkeypatch.setenv("SAHELPREDICT_DOSSIER_TRAVAIL", str(tmp_path / "travail"))
    config.reglages.cache_clear()

    class Processus:
        def wait(self):
            return 0

    monkeypatch.setattr(preparer_publication, "_demarrer", lambda travail_id, dossier: Processus())
    try:
        r = client.post(f"{URL}/publications/preparations")
    finally:
        config.reglages.cache_clear()
    assert r.status_code == 202, r.text
    (e,) = entrees(bd, "preparation_lancee")
    assert (e.acteur_id, e.cible, e.details) == (admin.id, f"travail:{r.json()['id']}", {"source": "hdx"})
    assert e.ip


def test_lancer_refuse_un_chemin_du_client(client, bd, admin, lancement_factice):
    """Seul un fichier déposé est accepté : un chemin de serveur envoyé en texte n'est jamais lu."""
    r = client.post(f"{URL}/publications/preparations", data={"fichier": "/etc/passwd"})
    assert r.status_code == 422
    assert lancement_factice == [] and entrees(bd, "preparation_lancee") == []


def test_fichier_trop_volumineux(client, bd, admin, lancement_factice, monkeypatch):
    from sahelapi.routes import admin_publications

    assert admin_publications.TAILLE_MAX == 50 * 1024 * 1024
    monkeypatch.setattr(admin_publications, "TAILLE_MAX", 1000)
    r = client.post(f"{URL}/publications/preparations", files={"fichier": ("pam.csv", b"x" * 1001)})
    assert r.status_code == 413
    assert r.json()["detail"] == "Fichier trop volumineux (50 Mo au plus)."
    assert lancement_factice == [] and entrees(bd, "preparation_lancee") == []
    assert client.post(f"{URL}/publications/preparations",
                       files={"fichier": ("pam.csv", b"x" * 1000)}).status_code == 202


def test_lancer_refuse(client, bd, admin, monkeypatch):
    def refuser(bd, **_):
        raise ErreurPreparation(preparer_publication.MSG_EN_COURS)

    monkeypatch.setattr(preparer_publication, "lancer", refuser)
    r = client.post(f"{URL}/publications/preparations")
    assert r.status_code == 409 and r.json()["detail"] == "Une préparation est déjà en cours."
    assert entrees(bd, "preparation_lancee") == []


def test_journal_apres_lancer(client, bd, admin, monkeypatch, tmp_path):
    """``lancer`` valide sa propre transaction : l'entrée du journal est écrite après, dans sa propre
    validation, et survit au rollback que ``lancer`` ferait sur la session de l'appelant."""
    monkeypatch.setenv("SAHELPREDICT_DOSSIER_TRAVAIL", str(tmp_path / "travail"))
    config.reglages.cache_clear()
    demarres = []

    class Processus:
        def wait(self):
            return 0

    monkeypatch.setattr(preparer_publication, "_demarrer", lambda tid, d: demarres.append(tid) or Processus())
    try:
        r = client.post(f"{URL}/publications/preparations")
    finally:
        config.reglages.cache_clear()
    assert r.status_code == 202, r.text
    assert demarres == [r.json()["id"]]
    assert [e.cible for e in entrees(bd, "preparation_lancee")] == [f"travail:{r.json()['id']}"]


# --- Suivi d'un travail ---

def _travail_ancien(bd, minutes=2):
    etapes = preparer_publication.etapes_initiales()
    etapes[0] |= {"statut": "ok"}
    etapes[1] |= {"statut": "en_cours"}
    t = Travail(type="preparation_publication", statut="en_cours", source="hdx", etapes=etapes,
                debut=datetime.now(UTC) - timedelta(minutes=minutes))
    bd.add(t)
    bd.commit()
    return t


def test_est_interrompu(bd):
    recent = _travail_ancien(bd, minutes=0)
    assert preparer_publication.est_interrompu(bd, recent) is False
    bd.rollback()
    recent.statut = "termine"
    bd.commit()
    ancien = _travail_ancien(bd)
    with db.moteur().connect() as autre:
        autre.execute(text("SELECT pg_advisory_lock(hashtext('sahelpredict:preparation'))"))
        try:
            assert preparer_publication.est_interrompu(bd, ancien) is False  # processus vivant
            bd.rollback()
        finally:
            autre.execute(text("SELECT pg_advisory_unlock(hashtext('sahelpredict:preparation'))"))
            autre.commit()
    assert preparer_publication.est_interrompu(bd, ancien) is True
    bd.rollback()
    bd.refresh(ancien)
    assert ancien.statut == "en_cours"  # lecture seule


def test_travail_interrompu_signale_sans_modification(client, bd, admin):
    t = _travail_ancien(bd)
    r = client.get(f"{URL}/travaux/{t.id}")
    assert r.status_code == 200, r.text
    corps = r.json()
    assert corps["interrompu"] is True and corps["statut"] == "echec" and corps["statut_libelle"] == "Échec"
    assert corps["etapes"][1]["statut"] == "echec"
    assert corps["etapes"][1]["message"] == f"Préparation interrompue{NBSP}: le processus s'est arrêté."
    assert [e["statut"] for e in corps["etapes"][2:]] == ["a_faire"] * 4
    bd.expire_all()
    assert bd.get(Travail, t.id).statut == "en_cours" and bd.get(Travail, t.id).etapes[1]["statut"] == "en_cours"
    # Le verrou d'essai pris par la lecture a été relâché à la fin de la requête.
    with db.moteur().connect() as autre:
        assert autre.scalar(text("SELECT pg_try_advisory_lock(hashtext('sahelpredict:preparation'))"))
        autre.execute(text("SELECT pg_advisory_unlock(hashtext('sahelpredict:preparation'))"))
        autre.commit()


def test_travail_inconnu(client, bd, admin):
    assert client.get(f"{URL}/travaux/999").status_code == 404


# --- Liste et détail des publications ---

def test_liste_des_publications(client, base_archives, admin, tmp_path):
    pub = brouillon_synthetique(base_archives, tmp_path)
    r = client.get(f"{URL}/publications")
    assert r.status_code == 200, r.text
    liste = r.json()
    assert liste[0]["id"] == pub.id and liste[0]["statut_libelle"] == "Brouillon"
    assert [p["cree_le"] for p in liste] == sorted((p["cree_le"] for p in liste), reverse=True)
    assert {p["statut"] for p in liste[1:]} == {"publiee"}
    assert liste[0]["travail_id"] is not None and liste[0]["auteur_libelle"] == "système"
    assert liste[0]["empreinte_donnees"] == pub.empreinte_donnees


def test_detail_et_apercu(client, base_archives, admin, tmp_path):
    pub = brouillon_synthetique(base_archives, tmp_path)
    r = client.get(f"{URL}/publications/{pub.id}")
    assert r.status_code == 200, r.text
    d = r.json()
    assert d["publication"]["statut"] == "brouillon" and d["publication"]["mois_origine"] == "2026-11"
    assert len(d["apercu_h3"]) == 120
    assert {l["mois_cible"] for l in d["apercu_h3"]} == {"2027-02"}
    assert all(l["reference"] is not None and l["prevision"] == 9999.0 for l in d["apercu_h3"])
    assert all(l["borne_basse"] is not None and l["borne_haute"] is not None for l in d["apercu_h3"])
    assert all(l["libelle_reference"] == "naïve corrigée" for l in d["apercu_h3"])
    assert len(d["apercu_h4"]) == 120 and {l["mois_cible"] for l in d["apercu_h4"]} == {"2027-03"}
    assert d["publiable"] is True and d["motif_non_publiable"] is None and d["acquittement_requis"] is False
    assert d["rapport"]["niveau"] == "ok" and d["rapport"]["niveau_libelle"] == "Conforme"
    assert d["rapport"]["controles"][0]["niveau_libelle"] == "Conforme"
    assert d["travail"]["publication_id"] == pub.id and d["travail"]["statut_libelle"] == "Terminé"
    # Qualité : sur les prix déjà publiés (fenêtre de 24 mois jusqu'à 2026-10).
    attendues = affichage.qualites(base_archives, "2026-10")
    l = d["apercu_h3"][0]
    q = attendues[(l["market_id"], l["cereale"])]
    assert l["qualite"] == {"figees_24m": q.figees_24m, "manquants_24m": q.manquants_24m,
                            "suspects_24m": q.suspects_24m}


def test_detail_publication_archivee(client, base_archives, admin):
    pub = base_archives.query(Publication).filter_by(source="archive", methode="modele",
                                                     mois_origine="2026-10").one()
    d = client.get(f"{URL}/publications/{pub.id}").json()
    assert d["travail"] is None and d["rapport"] is None and d["publiable"] is False
    assert d["motif_non_publiable"] == f"Cette publication n'est plus un brouillon (statut{NBSP}: Publiée)."
    assert {l["mois_cible"] for l in d["apercu_h3"]} == {"2027-01"} and d["apercu_h4"] == []
    assert client.get(f"{URL}/publications/999").status_code == 404


def test_grille_publication_brouillon(base_archives, tmp_path):
    pub = brouillon_synthetique(base_archives, tmp_path, valeur=500.0)
    grille = affichage.grille_publication(base_archives, pub, 3)
    assert len(grille) == 120 and all(l.prevision == 500.0 and l.horizon == 3 for l in grille)
    assert all(l.mois_origine == "2026-11" for l in grille)


# --- Publier ---

def test_attention_exige_l_acquittement(client, base_archives, admin, tmp_path):
    pub = brouillon_synthetique(base_archives, tmp_path, rapport_niveau="attention")
    d = client.get(f"{URL}/publications/{pub.id}").json()
    assert d["acquittement_requis"] is True and d["publiable"] is True
    r = client.post(f"{URL}/publications/{pub.id}/publier", json={"acquittement": False})
    assert r.status_code == 422
    assert r.json()["detail"] == ("Cochez la case de prise de connaissance des contrôles à examiner "
                                  "avant de publier.")
    assert base_archives.get(Publication, pub.id).statut == "brouillon"
    r = client.post(f"{URL}/publications/{pub.id}/publier", json={"acquittement": True})
    assert r.status_code == 200, r.text
    assert r.json()["statut"] == "publiee" and r.json()["statut_libelle"] == "Publiée"
    assert entrees(base_archives, "publication_publiee")[0].details["acquittement"] is True


def test_bloquant_interdit(client, base_archives, admin, tmp_path):
    pub = brouillon_synthetique(base_archives, tmp_path, rapport_niveau="bloquant")
    d = client.get(f"{URL}/publications/{pub.id}").json()
    assert d["publiable"] is False
    assert d["motif_non_publiable"] == f"Contrôles bloquants{NBSP}: publication impossible."
    r = client.post(f"{URL}/publications/{pub.id}/publier", json={"acquittement": True})
    assert r.status_code == 409 and r.json()["detail"] == f"Contrôles bloquants{NBSP}: publication impossible."
    assert base_archives.query(func.max(Prix.mois)).scalar() == "2026-10"
    assert entrees(base_archives, "publication_publiee") == []


def test_publier_charge_les_prix_et_fige(client, base_archives, admin, tmp_path):
    bd = base_archives
    pub = brouillon_synthetique(bd, tmp_path, valeur=9999.0)
    r = client.post(f"{URL}/publications/{pub.id}/publier", json={"acquittement": False})
    assert r.status_code == 200, r.text
    corps = r.json()
    assert corps["statut"] == "publiee" and corps["publiee_par_libelle"] == "Adam Min (admin@sp.org)"
    bd.expire_all()
    pub = bd.get(Publication, pub.id)
    assert pub.statut == "publiee" and pub.publiee_par == admin.id and pub.publiee_le is not None
    assert bd.query(func.max(Prix.mois)).scalar() == "2026-11"
    nouveaux = bd.query(Prix).filter_by(mois="2026-11").all()
    assert len(nouveaux) == 120
    assert len({p.charge_le for p in nouveaux}) == 1
    assert all(p.charge_le < pub.publiee_le for p in nouveaux)
    assert pub.publiee_le - nouveaux[0].charge_le == timedelta(milliseconds=1)
    travail = bd.query(Travail).filter_by(publication_id=pub.id).one()
    statuts = {e["code"]: e["statut"] for e in travail.etapes}
    assert statuts["relecture"] == "ok" and statuts["publication"] == "ok"
    message = next(e["message"] for e in travail.etapes if e["code"] == "publication")
    assert message == f"Publiée{NBSP}: 120 prix nouveaux, 0 prix révisé."
    (e,) = entrees(bd, "publication_publiee")
    assert (e.acteur_id, e.cible) == (admin.id, f"publication:{pub.id}")
    assert e.details == {"mois_origine": "2026-11", "acquittement": False, "prix_nouveaux": 120,
                         "prix_revises": 0, "notifications": 0}
    # Du point de vue d'un analyste : réunion de janvier 2027 (cible février), origine 2026-11.
    creer_compte_actif(bd, "analyste@example.org")
    analyste = client.__class__(client.app, headers={"Origin": "http://localhost:3000"})
    with analyste:
        assert connecter(analyste, "analyste@example.org").status_code == 200
        reunion = analyste.get("/api/v1/reunions/2027-01").json()
        assert reunion["mois_origine"] == "2026-11" and reunion["horizon"] == 3
        assert reunion["dernier_mois_publie"] == "2026-11"
        assert {l["prevision"] for l in reunion["lignes"]} == {9999.0}
    # Immuable : une seconde publication ou un abandon sont refusés.
    message = f"Cette publication n'est plus un brouillon (statut{NBSP}: Publiée)."
    r = client.post(f"{URL}/publications/{pub.id}/publier", json={"acquittement": True})
    assert r.status_code == 409 and r.json()["detail"] == message
    r = client.post(f"{URL}/publications/{pub.id}/abandonner")
    assert r.status_code == 409 and r.json()["detail"] == message
    assert len(entrees(bd, "publication_publiee")) == 1 and entrees(bd, "publication_abandonnee") == []


def test_publier_enregistre_les_revisions(client, base_archives, admin, tmp_path):
    bd = base_archives
    pub = brouillon_synthetique(bd, tmp_path)
    travail = bd.query(Travail).filter_by(publication_id=pub.id).one()
    chemin = preparer_publication.dossier_du_travail(travail) / preparer_publication.CSV_PREPARE
    df = pd.read_csv(chemin, dtype={"mois": str})
    i = df.index[(df.mois == "2026-10") & df.prix.notna()][0]
    df.loc[i, "prix"] = df.loc[i, "prix"] + 7.0
    df.to_csv(chemin, index=False)
    pub.empreinte_donnees = hashlib.sha256(chemin.read_bytes()).hexdigest()
    bd.commit()
    assert client.post(f"{URL}/publications/{pub.id}/publier", json={}).status_code == 200
    (e,) = entrees(bd, "publication_publiee")
    assert (e.details["prix_nouveaux"], e.details["prix_revises"]) == (120, 1)
    assert bd.query(RevisionPrix).count() == 1


def test_donnees_de_travail_modifiees(client, base_archives, admin, tmp_path):
    pub = brouillon_synthetique(base_archives, tmp_path)
    travail = base_archives.query(Travail).filter_by(publication_id=pub.id).one()
    chemin = preparer_publication.dossier_du_travail(travail) / preparer_publication.CSV_PREPARE
    with open(chemin, "a", encoding="utf-8") as f:
        f.write("\n")
    attendu = f"Les données de travail ont changé depuis la préparation{NBSP}: préparez une nouvelle publication."
    d = client.get(f"{URL}/publications/{pub.id}").json()
    assert d["publiable"] is False and d["motif_non_publiable"] == attendu
    r = client.post(f"{URL}/publications/{pub.id}/publier", json={"acquittement": True})
    assert r.status_code == 409 and r.json()["detail"] == attendu
    chemin.unlink()
    r = client.post(f"{URL}/publications/{pub.id}/publier", json={"acquittement": True})
    assert r.status_code == 409 and r.json()["detail"] == attendu
    assert base_archives.query(func.max(Prix.mois)).scalar() == "2026-10"


def test_publication_plus_recente_entre_temps(client, base_archives, admin, tmp_path):
    bd = base_archives
    pub = brouillon_synthetique(bd, tmp_path)
    # Des prix de 2026-11 arrivent par un autre chemin : l'origine du brouillon n'est plus nouvelle.
    x = bd.query(Prix).filter_by(mois="2026-10").first()
    bd.add(Prix(market_id=x.market_id, cereale=x.cereale, mois="2026-11", prix_brut=200.0, prix=200.0))
    bd.commit()
    attendu = f"Une publication plus récente a été publiée entre-temps{NBSP}: préparez-en une nouvelle."
    r = client.post(f"{URL}/publications/{pub.id}/publier", json={"acquittement": True})
    assert r.status_code == 409 and r.json()["detail"] == attendu


MSG_SANS_RAPPORT = (f"Ce brouillon n'a pas de rapport de qualité conservé{NBSP}: publication impossible "
                    "(préparez une nouvelle publication).")


def test_brouillon_sans_travail_refuse(client, base_archives, admin, tmp_path):
    bd = base_archives
    pub = brouillon_synthetique(bd, tmp_path)
    bd.query(Travail).filter_by(publication_id=pub.id).delete()
    bd.commit()
    d = client.get(f"{URL}/publications/{pub.id}").json()
    assert d["publiable"] is False and d["motif_non_publiable"] == MSG_SANS_RAPPORT
    r = client.post(f"{URL}/publications/{pub.id}/publier", json={"acquittement": True})
    assert r.status_code == 409 and r.json()["detail"] == MSG_SANS_RAPPORT
    assert bd.query(func.max(Prix.mois)).scalar() == "2026-10"
    assert entrees(bd, "publication_publiee") == []


def test_brouillon_sans_rapport_refuse(client, base_archives, admin, tmp_path):
    bd = base_archives
    pub = brouillon_synthetique(bd, tmp_path)
    travail = bd.query(Travail).filter_by(publication_id=pub.id).one()
    travail.etapes = [{**e, "resultat": None} if e["code"] == "controles" else e for e in travail.etapes]
    bd.commit()
    r = client.post(f"{URL}/publications/{pub.id}/publier", json={"acquittement": True})
    assert r.status_code == 409 and r.json()["detail"] == MSG_SANS_RAPPORT
    bd.expire_all()
    assert bd.get(Publication, pub.id).statut == "brouillon"
    assert bd.query(func.max(Prix.mois)).scalar() == "2026-10"


def test_publier_est_atomique(client, base_archives, admin, tmp_path, monkeypatch):
    """Échec du journal après le chargement des prix : rien n'est validé (prix, statut, révisions, journal)."""
    bd = base_archives
    pub = brouillon_synthetique(bd, tmp_path)
    travail = bd.query(Travail).filter_by(publication_id=pub.id).one()
    etapes_avant = [dict(e) for e in travail.etapes]
    journal_avant = bd.query(EntreeJournal).count()  # connexion de l'administrateur
    from taches import charger_donnees as cd

    fusions = []
    vraie_fusion = cd.fusionner_prix

    def fusion_espionnee(*args, **kwargs):
        resultat = vraie_fusion(*args, **kwargs)
        fusions.append(resultat)
        return resultat

    def journal_en_panne(*args, **kwargs):
        assert fusions, "le journal doit être appelé après fusionner_prix"
        raise RuntimeError("journal indisponible")

    monkeypatch.setattr(cd, "fusionner_prix", fusion_espionnee)
    monkeypatch.setattr(publications, "journaliser", journal_en_panne)
    with pytest.raises(RuntimeError, match="journal indisponible"):
        publications.publier(bd, pub.id, admin.id, acquittement=False, ip=None)
    assert fusions and fusions[0].nouveaux == 120  # les prix avaient bien été fusionnés dans la transaction
    bd.expire_all()
    assert bd.get(Publication, pub.id).statut == "brouillon"
    assert bd.get(Publication, pub.id).publiee_le is None
    assert bd.query(Prix).filter_by(mois="2026-11").count() == 0
    assert bd.query(RevisionPrix).count() == 0
    assert bd.query(EntreeJournal).count() == journal_avant and entrees(bd, "publication_publiee") == []
    assert bd.query(Travail).filter_by(publication_id=pub.id).one().etapes == etapes_avant


def test_message_de_relecture_apres_prise_de_connaissance(client, base_archives, admin, tmp_path):
    bd = base_archives
    pub = brouillon_synthetique(bd, tmp_path, rapport_niveau="attention")
    assert client.post(f"{URL}/publications/{pub.id}/publier", json={"acquittement": True}).status_code == 200
    bd.expire_all()
    travail = bd.query(Travail).filter_by(publication_id=pub.id).one()
    message = next(e["message"] for e in travail.etapes if e["code"] == "relecture")
    assert message == ("Relue par un administrateur. Prise de connaissance des contrôles à examiner "
                       "confirmée.")


def test_publier_inconnue(client, bd, admin):
    assert client.post(f"{URL}/publications/999/publier", json={"acquittement": True}).status_code == 404
    assert client.post(f"{URL}/publications/999/abandonner").status_code == 404


# --- Abandonner ---

def test_abandonner(client, base_archives, admin, tmp_path):
    bd = base_archives
    pub = brouillon_synthetique(bd, tmp_path)
    r = client.post(f"{URL}/publications/{pub.id}/abandonner")
    assert r.status_code == 200, r.text
    assert r.json()["statut"] == "abandonnee" and r.json()["statut_libelle"] == "Abandonnée"
    assert r.json()["abandonnee_le"] is not None and r.json()["publiee_le"] is None
    bd.expire_all()
    assert bd.get(Publication, pub.id).statut == "abandonnee"
    assert bd.query(func.max(Prix.mois)).scalar() == "2026-10"
    travail = bd.query(Travail).filter_by(publication_id=pub.id).one()
    etapes = {e["code"]: e for e in travail.etapes}
    assert etapes["relecture"]["statut"] == "ok"
    assert (etapes["publication"]["statut"], etapes["publication"]["message"]) == ("ignoree", "Abandonnée")
    (e,) = entrees(bd, "publication_abandonnee")
    assert (e.acteur_id, e.cible, e.details) == (admin.id, f"publication:{pub.id}", {"mois_origine": "2026-11"})
    r = client.post(f"{URL}/publications/{pub.id}/publier", json={"acquittement": True})
    assert r.status_code == 409
    assert r.json()["detail"] == f"Cette publication n'est plus un brouillon (statut{NBSP}: Abandonnée)."
    # Une nouvelle préparation n'est plus bloquée par ce brouillon.
    assert bd.query(Publication).filter_by(statut="brouillon").count() == 0


# --- Confidentialité et concurrence ---

def test_brouillon_jamais_visible_des_analystes(client_connecte, base_archives, tmp_path):     # RF n° 3
    brouillon_synthetique(base_archives, tmp_path, valeur=9999.0)
    c = client_connecte
    assert all(x["mois_reunion"] != "2027-02" for x in c.get("/api/v1/reunions").json())
    for url in ("/api/v1/reunions/2027-01", "/api/v1/regions/synthese?mois_reunion=2027-01",
                "/api/v1/marches/129?mois_reunion=2027-01", "/api/v1/marches/129/previsions-passees?cereale=mil",
                "/api/v1/exports/2026-12/liste.xlsx"):
        r = c.get(url)
        assert "9999" not in (r.text if "xlsx" not in url else cellules(r.content)), url
    assert c.get("/api/v1/reunions/2026-12").json()["dernier_mois_publie"] == "2026-10"
    assert c.get("/api/v1/admin/publications").status_code == 403


def test_publications_concurrentes(base_archives, tmp_path):                                   # RF n° 1
    bd = base_archives
    pub = brouillon_synthetique(bd, tmp_path)
    admins = [creer_compte_actif(bd, f"admin{i}@sp.org", role="administrateur") for i in (1, 2)]
    barriere = threading.Barrier(2)
    resultats: list = [None, None]

    def publier(i):
        with db.SessionLocal() as s:
            barriere.wait()
            try:
                resultats[i] = publications.publier(s, pub.id, admins[i].id, acquittement=False, ip=None).statut
            except HTTPException as e:
                resultats[i] = e

    fils = [threading.Thread(target=publier, args=(i,)) for i in (0, 1)]
    for f in fils:
        f.start()
    for f in fils:
        f.join(timeout=120)
    succes = [r for r in resultats if r == "publiee"]
    echecs = [r for r in resultats if isinstance(r, HTTPException)]
    assert len(succes) == 1 and len(echecs) == 1, resultats
    assert echecs[0].status_code == 409
    bd.expire_all()
    nouveaux = bd.query(Prix).filter_by(mois="2026-11").all()
    assert len(nouveaux) == 120 and len({p.charge_le for p in nouveaux}) == 1
    assert bd.query(RevisionPrix).count() == 0
    assert len(entrees(bd, "publication_publiee")) == 1


# --- Reliquats des relectures précédentes ---

def test_dossier_travail_relatif_resolu_depuis_la_racine(monkeypatch):
    monkeypatch.setenv("SAHELPREDICT_DOSSIER_TRAVAIL", "plateforme/donnees/autre")
    config.reglages.cache_clear()
    try:
        r = reglages()
        assert r.dossier_travail.is_absolute()
        assert r.dossier_travail == r.racine_depot / "plateforme/donnees/autre"
    finally:
        config.reglages.cache_clear()
    monkeypatch.delenv("SAHELPREDICT_DOSSIER_TRAVAIL")
    assert reglages().dossier_travail == reglages().racine_depot / "plateforme/donnees/travail"
    config.reglages.cache_clear()


def test_json_des_resultats_d_etape():
    valeur = {"tableau": np.array([1, 2, 3]), "matrice": np.array([[1.5], [2.5]]), "entier": np.int64(4),
              "reel": np.float64(1.5), "ensemble": {3, 1, 2}, "noms": frozenset({"b", "a"}),
              "vrai": np.bool_(True)}
    assert preparer_publication._json(valeur) == {
        "tableau": [1, 2, 3], "matrice": [[1.5], [2.5]], "entier": 4, "reel": 1.5, "ensemble": [1, 2, 3],
        "noms": ["a", "b"], "vrai": True}


def test_separateur_des_milliers():
    assert confiance.entier_fr(16920) == f"16{NNBSP}920"
    assert confiance.entier_fr(1234567) == f"1{NNBSP}234{NNBSP}567"
    assert confiance.entier_fr(120) == "120"
    assert preparer_publication.message_nettoyage(16920, 40, "2026-11") == (
        f"16{NNBSP}920 lignes préparées pour 40 marchés, jusqu'à 2026-11.")


def test_arrivee_d_un_mois_est_sa_premiere_arrivee(base_archives):
    """Tous les prix d'un mois sont révisés après coup : l'arrivée reste la première, et une publication
    faite entre la première arrivée et la révision ne compte pas comme prévision de ce mois."""
    bd = base_archives
    t1, t2, t3 = (datetime(2026, 12, 20, tzinfo=UTC), datetime(2026, 12, 25, tzinfo=UTC),
                  datetime(2027, 1, 10, tzinfo=UTC))
    archive = bd.query(Publication).filter_by(source="archive", methode="modele", mois_origine="2026-08").one()
    lignes = bd.query(Prevision).filter_by(publication_id=archive.id, horizon=3).all()
    for p in lignes:
        bd.add(Prix(market_id=p.market_id, cereale=p.cereale, mois="2026-11", prix_brut=p.dernier_prix,
                    prix=p.dernier_prix, charge_le=t1))
    tardive = Publication(publiee_le=t2, source="calcul", methode="modele", mois_origine="2026-08")
    bd.add(tardive)
    bd.flush()
    for p in lignes:
        bd.add(Prevision(publication_id=tardive.id, market_id=p.market_id, cereale=p.cereale, horizon=3,
                         mois_cible="2026-11", dernier_prix=p.dernier_prix, prevision=1.0,
                         naive_corrigee=p.naive_corrigee, naive=p.naive))
    bd.commit()
    df = pd.DataFrame([{"market_id": p.market_id, "cereale": p.cereale, "mois": "2026-11",
                        "prix_brut": p.dernier_prix + 5.0, "prix": p.dernier_prix + 5.0,
                        "fige": False, "suspect": False, "interpole": False} for p in lignes])
    fusion = charger_donnees.fusionner_prix(bd, df, t3)
    bd.commit()
    assert len(fusion.revises) == len(lignes)
    assert {p.charge_le for p in bd.query(Prix).filter_by(mois="2026-11")} == {t3}
    assert confiance.arrivees_des_mois(bd) == [("2026-11", t1)]
    assert confiance.arrivees_des_mois(bd, avant=t3 + timedelta(days=1)) == [("2026-11", t1)]
    assert confiance.arrivees_des_mois(bd, avant=t2) == [("2026-11", t1)]
    assert confiance.publication_suivie(bd, "2026-11", t1, 3) == archive.id
    # Le bandeau compte l'archive (publiée avant la première arrivée), jamais la publication tardive.
    comptees = [p for p in lignes if p.naive_corrigee is not None]
    attendue = sum(abs(p.prevision - (p.dernier_prix + 5.0)) for p in comptees) / len(comptees)
    ((mois, _, mae_modele, _),) = confiance.avantages_mensuels(bd)
    assert mois == "2026-11" and mae_modele == pytest.approx(attendue)


def test_rechargement_en_insertion_seule(bd):
    """``charger`` (appelé par ``taches.initialiser``) n'écrase jamais un prix existant et n'enregistre
    aucune révision ; il n'ajoute que les clés absentes."""
    charger_donnees.charger(bd)
    x = bd.query(Prix).filter(Prix.prix.is_not(None), Prix.mois == "2026-10").first()
    cle = (x.market_id, x.cereale, x.mois)
    t = datetime(2027, 1, 20, tzinfo=UTC)
    df = pd.DataFrame([{"market_id": cle[0], "cereale": cle[1], "mois": cle[2], "prix_brut": x.prix + 9.0,
                        "prix": x.prix + 9.0, "fige": False, "suspect": False, "interpole": False}])
    charger_donnees.fusionner_prix(bd, df, t)  # prix chargé par une publication du lot 2
    bd.commit()
    autre = bd.query(Prix).filter(Prix.mois == "2026-09").first()
    cle_absente = (autre.market_id, autre.cereale, autre.mois)
    bd.delete(autre)
    bd.commit()
    total = bd.query(Prix).count()

    charger_donnees.charger(bd)
    bd.expire_all()
    p = bd.get(Prix, cle)
    assert p.charge_le == t and p.prix == pytest.approx(df.loc[0, "prix"])
    assert bd.query(RevisionPrix).count() == 1  # seulement celle de la publication
    assert bd.query(Prix).count() == total + 1 and bd.get(Prix, cle_absente) is not None
