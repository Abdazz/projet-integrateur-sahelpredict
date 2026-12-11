"""Suivi des prévisions archivées (GET /suivi) : mesures, état vide, exclusions, prix révisés."""
from datetime import datetime, timezone

import pandas as pd

from sahelapi import confiance
from sahelapi.modeles import Marche, Prevision, Prix, Publication
from sahelapi.suivi import MESSAGE_LOT_FINAL, MESSAGE_VIDE, SEUIL_EVENEMENT, mesures
from taches import charger_donnees

UTC = timezone.utc
PUBLIEE = datetime(2026, 12, 3, tzinfo=UTC)
ARRIVEE = datetime(2027, 1, 10, tzinfo=UTC)
# (marché, céréale, dernier prix, prévision, basse, haute, alerte, naïve corrigée, réalisé)
LIGNES = [
    (1, "mil", 200, 210, 190, 230, False, 205, 220),
    (1, "sorgho", 100, 130, 110, 150, True, 105, 125),
    (2, "mil", 100, 105, 95, 115, False, 100, 130),
    (2, "mais", 150, 170, 150, 190, True, 160, 150),
]


def semer_suivi(bd, publiee_le=PUBLIEE, mois_cible="2026-11", statut="publiee", arrivee=ARRIVEE, horizon=3):
    """Deux marchés (1 « Centre », 2 « Nord »), une publication « modele » d'origine 2026-08 visant
    ``mois_cible`` à ``horizon`` et les prix de ce mois chargés à ``arrivee``."""
    for market_id, nom, region in ((1, "Marché A", "Centre"), (2, "Marché B", "Nord")):
        if bd.get(Marche, market_id) is None:
            bd.add(Marche(market_id=market_id, nom=nom, region=region, latitude=12.0, longitude=-1.0))
    publication = Publication(statut=statut, publiee_le=publiee_le if statut == "publiee" else None,
                              source="calcul", methode="modele", mois_origine="2026-08")
    bd.add(publication)
    bd.flush()
    for m, c, dernier, prev, bas, haut, alerte, naive_c, realise in LIGNES:
        bd.add(Prevision(publication_id=publication.id, market_id=m, cereale=c, horizon=horizon,
                         mois_cible=mois_cible, dernier_prix=dernier, prevision=prev, borne_basse=bas,
                         borne_haute=haut, alerte=alerte, naive_corrigee=naive_c, naive=dernier,
                         variation_prevue=prev / dernier - 1))
        bd.merge(Prix(market_id=m, cereale=c, mois=mois_cible, prix_brut=realise, prix=realise, charge_le=arrivee))
    bd.commit()
    return publication


def test_mesures_du_mois(client_connecte, bd):
    semer_suivi(bd)
    s = client_connecte.get("/api/v1/suivi?horizon=3").json()
    m = s["mois"][0]
    assert (m["mois_cible"], m["cas"], m["mae_modele"], m["mae_reference"], m["avantage"]) == ("2026-11", 4, 15.0, 18.75, -3.75)
    assert m["couverture_pct"] == 75.0 and m["alertes"] == {"justes": 1, "manquees": 1, "fausses": 1}
    assert (m["mois_origine"], m["prix_revises"]) == ("2026-08", 0)
    regions = {r["region"]: (r["mae_modele"], r["mae_reference"], r["couverture_pct"]) for r in s["par_region"]}
    assert regions == {"Centre": (7.5, 17.5, 100.0), "Nord": (22.5, 20.0, 50.0)}
    cer = {c["cereale"]: (c["mae_modele"], c["mae_reference"]) for c in s["par_cereale"]}
    assert cer == {"mil": (17.5, 22.5), "sorgho": (5.0, 20.0), "mais": (20.0, 10.0)}
    assert {c["cereale"]: c["cereale_libelle"] for c in s["par_cereale"]}["mais"] == "maïs"
    assert s["cumul"]["mae_modele"] == 15.0 and s["cumul"]["cas"] == 4
    assert s["message_vide"] is None and s["horizon"] == 3 and s["debut_suivi"] == "2026-11"
    assert s["message_lot_final"] == MESSAGE_LOT_FINAL and s["lien_lot_final"] == "/methode#lot-final"


def test_suivi_vide(client_connecte, base_archives):
    s = client_connecte.get("/api/v1/suivi").json()
    assert s["mois"] == [] and s["message_vide"] == MESSAGE_VIDE
    assert s["cumul"] is None and s["par_region"] == [] and s["par_cereale"] == []
    assert s["horizon"] == 3
    assert f"suivi pour l'instant{confiance.NBSP}:" in MESSAGE_VIDE and f"suivi{confiance.NBSP}:" in MESSAGE_LOT_FINAL


def test_publication_posterieure_aux_prix_ignoree(client_connecte, bd):
    semer_suivi(bd, publiee_le=datetime(2027, 1, 11, tzinfo=UTC))
    s = client_connecte.get("/api/v1/suivi").json()
    assert s["mois"] == [] and s["message_vide"] == MESSAGE_VIDE


def test_brouillon_et_lot_final_exclus(client_connecte, bd):
    semer_suivi(bd, statut="brouillon")
    semer_suivi(bd, mois_cible="2026-10")  # lot final : cibles d'octobre 2026
    s = client_connecte.get("/api/v1/suivi").json()
    assert s["mois"] == [] and s["message_vide"] == MESSAGE_VIDE
    assert s["message_lot_final"] == MESSAGE_LOT_FINAL


def test_horizon_4_et_422(client_connecte, bd):
    semer_suivi(bd)
    s4 = client_connecte.get("/api/v1/suivi?horizon=4").json()
    assert s4["mois"] == [] and s4["horizon"] == 4
    assert client_connecte.get("/api/v1/suivi?horizon=5").status_code == 422
    assert client_connecte.get("/api/v1/suivi?horizon=2").status_code == 422
    semer_suivi(bd, mois_cible="2026-12", arrivee=datetime(2027, 2, 10, tzinfo=UTC), horizon=4)
    assert [m["mois_cible"] for m in client_connecte.get("/api/v1/suivi?horizon=4").json()["mois"]] == ["2026-12"]


def test_suivi_exige_une_session(client):
    assert client.get("/api/v1/suivi").status_code == 401


def test_suivi_compte_les_prix_revises(client_connecte, bd):                   # RF n° 4
    semer_suivi(bd)
    revise = datetime(2027, 2, 10, tzinfo=UTC)
    df = pd.DataFrame([dict(market_id=m, cereale=c, mois="2026-11", prix_brut=r, prix=120.0 if (m, c) == (2, "mil") else r,
                            fige=False, suspect=False, interpole=False) for m, c, *_, r in LIGNES])
    fusion = charger_donnees.fusionner_prix(bd, df, revise)
    bd.commit()
    assert len(fusion.revises) == 1
    s = client_connecte.get("/api/v1/suivi").json()
    m = s["mois"][0]
    assert m["mae_modele"] == 12.5 and m["prix_revises"] == 1
    assert m["mois_cible"] == "2026-11" and len(s["mois"]) == 1
    # Un prix chargé tardivement pour un autre marché n'est pas une révision.
    assert confiance.arrivees_des_mois(bd) == [("2026-11", ARRIVEE)]


def test_prix_tardif_non_revise_n_est_pas_compte(client_connecte, bd):
    semer_suivi(bd)
    bd.merge(Prix(market_id=1, cereale="mil", mois="2026-11", prix_brut=220.0, prix=220.0,
                  charge_le=datetime(2027, 2, 1, tzinfo=UTC)))
    bd.commit()
    assert client_connecte.get("/api/v1/suivi").json()["mois"][0]["prix_revises"] == 0


def test_mesures_fonction_pure():
    assert SEUIL_EVENEMENT == 0.20
    vide = mesures([])
    assert (vide.cas, vide.mae_modele, vide.avantage, vide.couverture_pct) == (0, None, None, None)
    l = confiance.LigneSuivie(1, "Centre", "mil", 110.0, 100.0, 90.0, 110.0, True, 100.0, 120.0, ARRIVEE)
    m = mesures([l])
    # 120 / 100 - 1 = 20 % exactement : pas une hausse de plus de 20 %.
    assert (m.alertes.justes, m.alertes.manquees, m.alertes.fausses) == (0, 0, 1)
    assert m.couverture_pct == 0.0  # 120 hors de [90 ; 110]
    sans_bornes = confiance.LigneSuivie(1, "Centre", "mil", 110.0, None, None, None, None, 100.0, 125.0, ARRIVEE)
    m = mesures([sans_bornes])
    assert m.couverture_pct is None and m.cas == 0 and m.alertes.manquees == 1
