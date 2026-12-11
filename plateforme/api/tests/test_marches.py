"""Tests des routes de marché : liste, fiche (voisins, aperçu), séries et prévisions passées."""
import math
from datetime import datetime, timedelta, timezone

import pytest

from sahelapi import confiance
from sahelapi.confiance import EtatConfiance
from sahelapi.affichage import lire_calibration

from sahelapi.modeles import Marche, Prevision, Prix, Publication
from taches import publier

MESSAGE_404 = "Marché inconnu ou non couvert"


def _marche(bd, nom):
    return bd.query(Marche).filter_by(nom=nom).one()


def _haversine(a, b):
    p1, p2 = math.radians(a.latitude), math.radians(b.latitude)
    d = p2 - p1
    dl = math.radians(b.longitude - a.longitude)
    h = math.sin(d / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * 6371.0088 * math.asin(math.sqrt(h))


def test_quarante_marches(client_connecte, base_archives):
    r = client_connecte.get("/api/v1/marches").json()
    assert len(r) == 40
    assert set(r[0]) == {"market_id", "nom", "region", "region_libelle", "latitude", "longitude"}
    assert "Dori" not in {m["nom"] for m in r}


def test_fiche_boromo(client_connecte, base_archives, bd):
    boromo = _marche(bd, "Boromo")
    f = client_connecte.get(f"/api/v1/marches/{boromo.market_id}?mois_reunion=2026-12").json()
    assert (f["nom"], f["region"]) == ("Boromo", boromo.region)
    assert len(f["voisins"]) == 3 and len(f["lignes"]) == 3
    assert all(v["market_id"] != boromo.market_id for v in f["voisins"])
    distances = [v["distance_km"] for v in f["voisins"]]
    assert distances == sorted(distances)
    autres = sorted((m for m in bd.query(Marche).all() if m.market_id != boromo.market_id),
                    key=lambda m: _haversine(boromo, m))
    assert [v["market_id"] for v in f["voisins"]] == [m.market_id for m in autres[:3]]
    assert distances == [round(_haversine(boromo, m), 1) for m in autres[:3]]
    assert all(len(v["lignes"]) == 3 for v in f["voisins"])
    # Les lignes de la fiche sont celles de la grille de la réunion pour ce marché.
    grille = client_connecte.get("/api/v1/reunions/2026-12").json()["lignes"]
    assert f["lignes"] == [l for l in grille if l["market_id"] == boromo.market_id]
    assert f["apercu_mois_suivant"] == []        # les archives n'ont que h = 3
    assert set(f["qualite"]) == {"mil", "sorgho", "mais"}
    assert set(f["qualite"]["mil"]) == {"figees_24m", "manquants_24m", "suspects_24m"}


def test_fiche_libelles_des_cereales(client_connecte, base_archives, bd):
    """Les libellés viennent de l'API (source unique libelles.py), y compris sans aucune ligne."""
    m = _marche(bd, "Boromo")
    attendu = {"mil": "mil", "sorgho": "sorgho", "mais": "maïs"}
    avec = client_connecte.get(f"/api/v1/marches/{m.market_id}?mois_reunion=2026-12").json()
    sans = client_connecte.get(f"/api/v1/marches/{m.market_id}?mois_reunion=2027-06").json()
    assert avec["libelles_cereales"] == attendu
    assert sans["lignes"] == [] and sans["libelles_cereales"] == attendu


@pytest.mark.parametrize("market_id", [133, 999999])  # 133 : identifiant réel de Dori (WFP)
def test_dori_absent(client_connecte, base_archives, bd, market_id):
    assert bd.get(Marche, market_id) is None
    for chemin in (f"/marches/{market_id}", f"/marches/{market_id}?mois_reunion=2026-12",
                   f"/marches/{market_id}/series?cereale=mil",
                   f"/marches/{market_id}/previsions-passees?cereale=mil"):
        r = client_connecte.get(f"/api/v1{chemin}")
        assert r.status_code == 404 and r.json()["detail"] == MESSAGE_404, chemin


def test_serie_complete(client_connecte, base_archives, bd):
    m = _marche(bd, "Boromo")
    s = client_connecte.get(f"/api/v1/marches/{m.market_id}/series?cereale=mil").json()
    dernier = max(p.mois for p in bd.query(Prix).filter_by(market_id=m.market_id))
    assert s[0]["mois"] == "2015-01" and s[-1]["mois"] == dernier
    a1, m1 = map(int, dernier.split("-"))
    assert len(s) == (a1 - 2015) * 12 + m1
    assert [x["mois"] for x in s] == sorted({x["mois"] for x in s})
    assert set(s[0]) == {"mois", "prix", "fige", "suspect"}
    en_base = {p.mois: p.prix for p in bd.query(Prix).filter_by(market_id=m.market_id, cereale="mil")}
    assert all(isinstance(x["fige"], bool) and isinstance(x["suspect"], bool) for x in s)
    assert all(x["prix"] == en_base.get(x["mois"]) for x in s)
    assert all((x["prix"] is None) == (en_base.get(x["mois"]) is None) for x in s)


def test_serie_mois_manquant_est_nul(client_connecte, base_archives, bd):
    m = _marche(bd, "Boromo")
    bd.query(Prix).filter_by(market_id=m.market_id, cereale="mil", mois="2020-05").delete()
    bd.commit()
    s = client_connecte.get(f"/api/v1/marches/{m.market_id}/series?cereale=mil").json()
    x = next(x for x in s if x["mois"] == "2020-05")
    assert x == {"mois": "2020-05", "prix": None, "fige": False, "suspect": False}


def test_cereale_invalide(client_connecte, base_archives, bd):
    m = _marche(bd, "Boromo")
    for chemin in ("series", "previsions-passees"):
        assert client_connecte.get(f"/api/v1/marches/{m.market_id}/{chemin}?cereale=riz").status_code == 422
        assert client_connecte.get(f"/api/v1/marches/{m.market_id}/{chemin}").status_code == 422


def test_previsions_passees_vide(client_connecte, base_archives, bd):
    m = _marche(bd, "Boromo")
    r = client_connecte.get(f"/api/v1/marches/{m.market_id}/previsions-passees?cereale=mil")
    assert r.status_code == 200 and r.json() == []


def test_previsions_passees_avec_realise(client_connecte, base_archives, bd):
    m = _marche(bd, "Boromo")
    p = bd.query(Prevision).join(Publication).filter(
        Prevision.market_id == m.market_id, Prevision.cereale == "mil", Prevision.horizon == 3,
        Publication.methode == "modele").first()
    pub = bd.get(Publication, p.publication_id)
    # Prix réalisé arrivé après la publication : la prévision compte.
    bd.add(Prix(market_id=m.market_id, cereale="mil", mois=p.mois_cible, prix_brut=300.0, prix=300.0,
                charge_le=pub.publiee_le + timedelta(days=1)))
    bd.commit()
    r = client_connecte.get(f"/api/v1/marches/{m.market_id}/previsions-passees?cereale=mil").json()
    assert len(r) >= 1
    x = next(x for x in r if x["mois_cible"] == p.mois_cible)
    assert x["realise"] == 300.0 and x["prevision"] == pytest.approx(p.prevision)
    assert x["erreur"] == pytest.approx(p.prevision - 300.0)
    # Prix arrivé avant la publication : exclu.
    bd.query(Prix).filter_by(market_id=m.market_id, cereale="mil", mois=p.mois_cible).update(
        {"charge_le": pub.publiee_le - timedelta(days=1)})
    bd.commit()
    r = client_connecte.get(f"/api/v1/marches/{m.market_id}/previsions-passees?cereale=mil").json()
    assert all(x["mois_cible"] != p.mois_cible for x in r)


def test_apercu_mois_suivant(client_connecte, bd):
    from taches import charger_donnees

    charger_donnees.charger(bd)
    publier.publier(bd, "2026-10")
    m = _marche(bd, "Boromo")
    f = client_connecte.get(f"/api/v1/marches/{m.market_id}?mois_reunion=2026-12").json()
    assert len(f["lignes"]) == 3 and {l["mois_cible"] for l in f["lignes"]} == {"2027-01"}
    assert len(f["apercu_mois_suivant"]) == 3
    assert {l["mois_cible"] for l in f["apercu_mois_suivant"]} == {"2027-02"}
    assert {l["horizon"] for l in f["apercu_mois_suivant"]} == {4}
    assert all(l["market_id"] == m.market_id for l in f["apercu_mois_suivant"])


def test_fiche_horizon_trop_ancien_et_sans_publication(client_connecte, base_archives, bd):
    m = _marche(bd, "Boromo")
    r = client_connecte.get(f"/api/v1/marches/{m.market_id}?mois_reunion=2027-06")
    assert r.status_code == 200
    assert r.json()["lignes"] == [] and all(v["lignes"] == [] for v in r.json()["voisins"])
    assert client_connecte.get(f"/api/v1/marches/{m.market_id}?mois_reunion=2026-06").status_code == 404
    assert client_connecte.get(f"/api/v1/marches/{m.market_id}?mois_reunion=2026-13").status_code == 422


def test_authentification_requise(client, base_archives, bd):
    m = _marche(bd, "Boromo")
    for chemin in ("/marches", f"/marches/{m.market_id}", f"/marches/{m.market_id}/series?cereale=mil",
                   f"/marches/{m.market_id}/previsions-passees?cereale=mil"):
        assert client.get(f"/api/v1{chemin}").status_code == 401


def test_apercu_en_mode_reference(client_connecte, bd, monkeypatch):
    from taches import charger_donnees

    charger_donnees.charger(bd)
    publier.publier(bd, "2026-10")
    vu = []

    def etat_reference(_bd, h, avant=None):
        vu.append(h)
        return EtatConfiance(etat="reference", grandeur="reference", message="test", sous_surveillance=True,
                             erreur_modele_3m=None, erreur_reference_3m=None, mois_de_suivi=0)

    monkeypatch.setattr(confiance, "etat_reunion", etat_reference)
    m = _marche(bd, "Boromo")
    f = client_connecte.get(f"/api/v1/marches/{m.market_id}?mois_reunion=2026-12").json()
    assert 4 in vu and f["apercu_mois_suivant"]
    calib = lire_calibration()["h4"]
    for l in f["apercu_mois_suivant"]:
        p = bd.query(Prevision).join(Publication).filter(
            Publication.mois_origine == "2026-10", Prevision.market_id == m.market_id,
            Prevision.cereale == l["cereale"], Prevision.horizon == 4).one()
        q10, q90 = calib["quantiles"][l["cereale"]]
        assert l["prevision"] == pytest.approx(p.naive_corrigee, abs=0.05)
        assert l["reference"] == pytest.approx(p.prevision, abs=0.05)
        assert l["borne_basse"] == pytest.approx(p.naive_corrigee * math.exp(q10), abs=0.05)
        assert l["borne_haute"] == pytest.approx(p.naive_corrigee * math.exp(q90), abs=0.05)
        assert l["alerte"] == ((p.naive_corrigee / p.dernier_prix - 1) > calib["seuil"])
