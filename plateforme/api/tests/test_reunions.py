"""Tests des routes de réunion : grille des prévisions, état de confiance, synthèse régionale."""
import math

import pytest

from sahelapi import confiance
from sahelapi.confiance import EtatConfiance
from sahelapi.modeles import Marche, Prix, Selection
from tests.conftest import lire_csv_archive_j7

MOTIF = "Pas de prix récent\u00a0: aucune prévision pour ce marché et cette céréale."


def test_reunion_de_decembre(client_connecte, base_archives):
    r = client_connecte.get("/api/v1/reunions/2026-12").json()
    assert (r["mois_cible"], r["mois_origine"], r["horizon"]) == ("2027-01", "2026-10", 3)
    assert r["etat"]["etat"] == "suivi_insuffisant"
    assert len(r["lignes"]) == 120
    archive = lire_csv_archive_j7(mois_origine="2026-10")
    assert r["chiffres"]["alertes"] == int(archive["alerte"].sum())
    assert r["dernier_mois_publie"] == "2026-10"
    assert set(r["chiffres"]["variation_moyenne_pct"]) == {"mil", "sorgho", "mais"}


def test_ligne_du_modele(client_connecte, base_archives):
    r = client_connecte.get("/api/v1/reunions/2026-12").json()
    archive = lire_csv_archive_j7(mois_origine="2026-10")
    a = archive.iloc[0]
    ligne = next(l for l in r["lignes"]
                 if l["market_id"] == int(a["market_id"]) and l["cereale"] == a["cereale"])
    assert ligne["prevision"] == pytest.approx(a["prevision"])
    assert (ligne["borne_basse"], ligne["borne_haute"]) == pytest.approx((a["borne_basse"], a["borne_haute"]))
    assert ligne["reference"] == pytest.approx(a["naive_corrigee"])
    assert ligne["libelle_reference"] == "naïve corrigée"
    assert ligne["variation_pct"] == round(100 * (a["prevision"] / a["dernier_prix"] - 1), 1)
    assert ligne["motif_absence"] is None and ligne["mois_cible"] == "2027-01" and ligne["horizon"] == 3
    assert set(ligne["qualite"]) == {"figees_24m", "manquants_24m", "suspects_24m"}
    assert ligne["selectionnee"] is False


def test_combinaison_sans_prevision(client_connecte, base_archives):          # Review Focus n° 2
    lignes = client_connecte.get("/api/v1/reunions/2026-12").json()["lignes"]
    absentes = [l for l in lignes if l["prevision"] is None]
    assert len(absentes) == 120 - len(lire_csv_archive_j7(mois_origine="2026-10"))
    assert absentes and all(l["motif_absence"] == MOTIF for l in absentes)
    assert all(l["borne_basse"] is None and l["variation_pct"] is None and l["alerte"] is False
               for l in absentes)


def test_mois_sans_publication(client_connecte, base_archives):               # Review Focus n° 1
    r404 = client_connecte.get("/api/v1/reunions/2026-06")
    assert r404.status_code == 404 and "Aucune publication pour la réunion de 2026-06" in r404.json()["detail"]
    r = client_connecte.get("/api/v1/reunions/2027-06")
    assert r.status_code == 200 and r.json()["etat"]["etat"] == "donnees_trop_anciennes"
    assert r.json()["lignes"] == [] and r.json()["chiffres"]["alertes"] == 0
    assert r.json()["chiffres"]["marches_suivis"] == 0
    assert client_connecte.get("/api/v1/reunions/2026-13").status_code == 422
    assert client_connecte.get("/api/v1/reunions/2026-1").status_code == 422
    assert client_connecte.get("/api/v1/reunions/2026-00").status_code == 422


def test_trop_ancien_sans_aucune_publication(client_connecte, bd):
    r = client_connecte.get("/api/v1/reunions/2027-06")
    assert r.status_code == 200 and r.json()["etat"]["etat"] == "donnees_trop_anciennes"
    assert r.json()["lignes"] == []


def test_liste_des_reunions(client_connecte, base_archives):
    r = client_connecte.get("/api/v1/reunions").json()
    assert [x["mois_reunion"] for x in r] == ["2026-12", "2026-11", "2026-10"]
    assert r[0] == {"mois_reunion": "2026-12", "mois_cible": "2027-01", "mois_origine": "2026-10", "horizon": 3}


def test_mode_reference(client_connecte, base_archives, monkeypatch):
    monkeypatch.setattr(confiance, "etat_reunion", lambda bd, h, avant=None: EtatConfiance(
        "reference", "reference", confiance.MESSAGE_REFERENCE, False, None, None, 3))
    r = client_connecte.get("/api/v1/reunions/2026-12").json()
    assert r["etat"]["etat"] == "reference"
    archive = lire_csv_archive_j7(mois_origine="2026-10")
    calibration = {"mil": (-0.16877336638630566, 0.19970838930930526),
                   "sorgho": (-0.15466395967577512, 0.1739407501618905),
                   "mais": (-0.1426795472920021, 0.17172896368410334)}
    par_cle = {(l["market_id"], l["cereale"]): l for l in r["lignes"]}
    attendues = 0
    for a in archive.itertuples():
        l = par_cle[(a.market_id, a.cereale)]
        q10, q90 = calibration[a.cereale]
        assert l["prevision"] == pytest.approx(a.naive_corrigee)
        assert l["reference"] == pytest.approx(a.prevision)
        assert l["libelle_reference"] == "modèle"
        assert l["borne_basse"] == pytest.approx(a.naive_corrigee * math.exp(q10), abs=0.06)
        assert l["borne_haute"] == pytest.approx(a.naive_corrigee * math.exp(q90), abs=0.06)
        alerte = (a.naive_corrigee / a.dernier_prix - 1) > 0.035
        assert l["alerte"] is alerte
        attendues += alerte
    assert r["chiffres"]["alertes"] == attendues


def test_synthese(client_connecte, base_archives):
    r = client_connecte.get("/api/v1/regions/synthese", params={"mois_reunion": "2026-12"}).json()
    assert 0 < len(r) <= 36
    assert [(x["region"], x["cereale"]) for x in r] == sorted((x["region"], x["cereale"]) for x in r)
    assert len({x["region"] for x in r}) == 12
    reunion = client_connecte.get("/api/v1/reunions/2026-12").json()
    assert sum(x["alertes"] for x in r) == reunion["chiffres"]["alertes"]
    assert all(len(x["marches_en_alerte"]) == x["alertes"] for x in r)
    assert client_connecte.get("/api/v1/regions/synthese", params={"mois_reunion": "2026-13"}).status_code == 422
    assert client_connecte.get("/api/v1/regions/synthese", params={"mois_reunion": "2026-06"}).status_code == 404
    vide = client_connecte.get("/api/v1/regions/synthese", params={"mois_reunion": "2027-06"})
    assert vide.status_code == 200 and vide.json() == []


def test_qualite_et_selection(client_connecte, base_archives, bd):
    r = client_connecte.get("/api/v1/reunions/2026-12").json()
    ligne = next(l for l in r["lignes"] if l["prevision"] is not None)
    mid, cer = ligne["market_id"], ligne["cereale"]
    mois = [f"2025-{m:02d}" for m in range(11, 13)] + ["2024-10"]  # 2024-10 est hors de la fenêtre de 24 mois
    bd.query(Prix).filter(Prix.market_id == mid, Prix.cereale == cer, Prix.mois.in_(mois)).update(
        {"fige": True, "suspect": True}, synchronize_session=False)
    bd.query(Prix).filter(Prix.market_id == mid, Prix.cereale == cer, Prix.mois == "2026-03").update(
        {"prix": None})
    compte_id = bd.execute(__import__("sqlalchemy").text("select id from comptes")).scalar()
    bd.add(Selection(compte_id=compte_id, mois_reunion="2026-12", market_id=mid, cereale=cer))
    bd.commit()
    r = client_connecte.get("/api/v1/reunions/2026-12").json()
    ligne = next(l for l in r["lignes"] if l["market_id"] == mid and l["cereale"] == cer)
    assert ligne["qualite"] == {"figees_24m": 2, "manquants_24m": 1, "suspects_24m": 2}
    assert ligne["selectionnee"] is True
    assert sum(l["selectionnee"] for l in r["lignes"]) == 1


def test_grille_complete_des_marches(client_connecte, base_archives, bd):
    r = client_connecte.get("/api/v1/reunions/2026-12").json()
    assert len({l["market_id"] for l in r["lignes"]}) == bd.query(Marche).count() == 40
    assert {l["cereale"] for l in r["lignes"]} == {"mil", "sorgho", "mais"}


def test_reunions_exigent_une_session(client, base_archives):
    assert client.get("/api/v1/reunions").status_code == 401
    assert client.get("/api/v1/reunions/2026-12").status_code == 401
    assert client.get("/api/v1/regions/synthese", params={"mois_reunion": "2026-12"}).status_code == 401
