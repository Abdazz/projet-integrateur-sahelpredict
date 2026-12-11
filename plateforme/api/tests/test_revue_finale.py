"""Corrections de la revue finale du lot 1 : bandeau par publication, mode référence, IP derrière Caddy,
publication, suivi, sélections, prévisions passées, purge et garde-fous des tests."""
import io
import ipaddress
import re
from datetime import datetime, timedelta, timezone
from pathlib import Path
from types import SimpleNamespace

import httpx
import pytest
from openpyxl import load_workbook
from pypdf import PdfReader
from starlette.applications import Starlette
from starlette.requests import Request
from starlette.responses import PlainTextResponse
from starlette.routing import Route
from uvicorn.middleware.proxy_headers import ProxyHeadersMiddleware

import predire
from sahelapi import affichage, confiance, securite
from sahelapi.modeles import EntreeJournal, Marche, Prevision, Prix, Publication, SessionCompte, Tentative
from sahelapi.schemas import Qualite
from taches import charger_donnees, publier, purger
from tests.conftest import base_de_test_valide, creer_compte_actif

NBSP = " "
COMPOSE = Path(__file__).resolve().parents[2] / "docker-compose.yml"
UTC = timezone.utc


# --- n° 8 : la base de test doit finir par _test ---

def test_conftest_refuse_une_base_qui_ne_finit_pas_par_test():
    assert base_de_test_valide("postgresql+psycopg://u:p@localhost:5434/sahelpredict_test")
    assert base_de_test_valide("postgresql+psycopg://u:p@localhost:5434/autre_test?sslmode=disable")
    assert not base_de_test_valide("postgresql+psycopg://u:p@localhost:5434/sahelpredict")
    assert not base_de_test_valide("postgresql+psycopg://u:p@localhost:5434/sahelpredict_test_vrai")
    assert not base_de_test_valide("postgresql+psycopg://u:p@localhost:5434/")


# --- n° 2 : adresse IP du client derrière Caddy ---

def _ip_de_caddy_et_drapeaux() -> tuple[str, str]:
    """Adresse fixe de Caddy et valeur de --forwarded-allow-ips de l'API, lues dans docker-compose.yml."""
    texte = COMPOSE.read_text(encoding="utf-8")
    caddy = re.search(r"\n  caddy:\n(?:    .*\n|\n)*?\s+ipv4_address:\s*([\d.]+)", texte)
    autorisees = re.search(r"--forwarded-allow-ips[= ]\"?([\d.]+)", texte)
    assert caddy and autorisees, "Caddy à adresse fixe et --forwarded-allow-ips attendus dans la composition"
    assert "--proxy-headers" in texte
    return caddy.group(1), autorisees.group(1)


def test_seul_caddy_est_un_relais_de_confiance():
    caddy, autorisees = _ip_de_caddy_et_drapeaux()
    assert caddy == autorisees


def test_ip_range_exclut_caddy():
    """Les adresses dynamiques du réseau relais (ip_range) ne peuvent jamais prendre l'adresse fixe de Caddy."""
    texte = COMPOSE.read_text(encoding="utf-8")
    # Bloc du réseau relais dans la section racine « networks: » (jusqu'à la section racine suivante).
    bloc = re.search(r"\nnetworks:\n  relais:\n((?:[ #].*\n|\n)*)", texte)
    assert bloc, "réseau relais attendu dans la section networks de la composition"
    sous_reseau = re.search(r"- subnet:\s*([\d./]+)", bloc.group(1))
    plage = re.search(r"\n\s+ip_range:\s*([\d./]+)", bloc.group(1))
    assert sous_reseau and plage, "subnet et ip_range attendus dans l'IPAM du réseau relais"
    sous_reseau, plage = ipaddress.ip_network(sous_reseau.group(1)), ipaddress.ip_network(plage.group(1))
    caddy, _ = _ip_de_caddy_et_drapeaux()
    assert sous_reseau == ipaddress.ip_network("172.30.41.0/24")
    assert plage.subnet_of(sous_reseau)
    assert ipaddress.ip_address(caddy) in sous_reseau
    assert ipaddress.ip_address(caddy) not in plage
    passerelle = re.search(r"\n\s+gateway:\s*([\d.]+)", bloc.group(1))
    assert passerelle, "passerelle fixée attendue (sinon Docker la prend dans ip_range)"
    assert ipaddress.ip_address(passerelle.group(1)) in sous_reseau
    assert passerelle.group(1) != caddy


def _appli_ip(confiance_ip: str):
    async def point(request: Request):
        return PlainTextResponse(securite.adresse_ip(request))
    return ProxyHeadersMiddleware(Starlette(routes=[Route("/ip", point)]), trusted_hosts=[confiance_ip])


@pytest.mark.anyio
@pytest.mark.parametrize("anyio_backend", ["asyncio"])
async def test_limiteur_prend_l_ip_transmise_par_caddy_seulement(anyio_backend):
    caddy, _ = _ip_de_caddy_et_drapeaux()
    appli = _appli_ip(caddy)
    # Requête venant de Caddy : X-Forwarded-For (réécrit par Caddy) donne l'adresse réelle du client.
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=appli, client=(caddy, 4000)),
                                 base_url="http://api") as c:
        assert (await c.get("/ip", headers={"X-Forwarded-For": "203.0.113.7"})).text == "203.0.113.7"
    # Requête directe (autre adresse) : l'en-tête envoyé par le client est ignoré.
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=appli, client=("172.31.99.9", 4000)),
                                 base_url="http://api") as c:
        assert (await c.get("/ip", headers={"X-Forwarded-For": "1.2.3.4"})).text == "172.31.99.9"


# --- Mise en place commune : trois mois de suivi défavorables, puis une réunion en mode référence ---

ARRIVEES = {"2026-11": datetime(2027, 1, 5, tzinfo=UTC), "2026-12": datetime(2027, 2, 5, tzinfo=UTC),
            "2027-01": datetime(2027, 3, 5, tzinfo=UTC)}


def _archive(bd, origine: str) -> Publication:
    return bd.query(Publication).filter_by(methode="modele", source="archive", mois_origine=origine).one()


def _ajouter_mois_defavorable(bd, mois: str, arrivee: datetime) -> None:
    """Prix réalisés égaux à la naïve corrigée : la référence ne se trompe pas, le modèle si."""
    for p in bd.query(Prevision).join(Publication).filter(
            Publication.source == "archive", Publication.methode == "modele",
            Prevision.horizon == 3, Prevision.mois_cible == mois, Prevision.naive_corrigee.is_not(None)):
        bd.merge(Prix(market_id=p.market_id, cereale=p.cereale, mois=mois, prix_brut=p.naive_corrigee,
                      prix=p.naive_corrigee, charge_le=arrivee))
    bd.commit()


def _publication_de_mars(bd, dernier_prix_nul: bool = False) -> Publication:
    """Publication du modèle d'origine 2027-01, publiée le 10/03/2027 : réunion de mars 2027 (cible avril)."""
    pub = Publication(publiee_le=datetime(2027, 3, 10, tzinfo=UTC), source="calcul", methode="modele",
                      mois_origine="2027-01")
    bd.add(pub)
    bd.flush()
    modeles = bd.query(Prevision).filter_by(publication_id=_archive(bd, "2026-10").id, horizon=3).all()
    for i, p in enumerate(modeles):
        bd.add(Prevision(publication_id=pub.id, market_id=p.market_id, cereale=p.cereale, horizon=3,
                         mois_cible="2027-04", dernier_prix=0.0 if (dernier_prix_nul and i == 0) else p.dernier_prix,
                         prevision=p.prevision, borne_basse=p.borne_basse, borne_haute=p.borne_haute,
                         variation_prevue=p.variation_prevue, alerte=p.alerte,
                         naive_corrigee=p.naive_corrigee, naive=p.naive))
    bd.commit()
    return pub


def _trois_mois_defavorables(bd) -> None:
    for mois, arrivee in ARRIVEES.items():
        _ajouter_mois_defavorable(bd, mois, arrivee)


# --- n° 6 et 11 : mode référence de bout en bout (base réelle) ---

def test_mode_reference_de_bout_en_bout(client_connecte, base_archives):
    bd = base_archives
    _trois_mois_defavorables(bd)
    pub = _publication_de_mars(bd, dernier_prix_nul=True)
    r = client_connecte.get("/api/v1/reunions/2027-03")
    assert r.status_code == 200, r.text
    d = r.json()
    assert (d["mois_origine"], d["horizon"]) == ("2027-01", 3)
    assert d["etat"]["etat"] == "reference" and d["etat"]["grandeur"] == "reference"
    assert d["etat"]["mois_de_suivi"] == 3
    assert d["etat"]["seuil_alerte_pct"] == 3.5
    assert "naïve corrigée" in d["etat"]["methode_intervalle"]
    sources = {(p.market_id, p.cereale): p for p in bd.query(Prevision).filter_by(publication_id=pub.id)}
    affichees = [l for l in d["lignes"] if l["prevision"] is not None]
    assert len(affichees) == len(sources)
    for l in affichees:
        p = sources[(l["market_id"], l["cereale"])]
        assert l["prevision"] == pytest.approx(round(p.naive_corrigee, 1))
        assert l["reference"] == pytest.approx(round(p.prevision, 1))
        assert l["libelle_reference"] == "modèle"
    # Dénominateur nul (n° 11) : pas d'erreur 500, ni variation ni alerte pour cette ligne.
    nulle = next(l for l in affichees if l["dernier_prix"] == 0)
    assert nulle["variation_pct"] is None and nulle["alerte"] is False
    # Exports : même seuil annoncé.
    seuil = f"Risque de hausse{NBSP}: hausse prévue de plus de 3,5{NBSP}%"
    wb = load_workbook(io.BytesIO(client_connecte.get("/api/v1/exports/2027-03/liste.xlsx").content))
    assert seuil in [str(c.value) for ligne in wb["Informations"].iter_rows() for c in ligne if c.value]
    pdf = client_connecte.get("/api/v1/exports/2027-03/note.pdf")
    assert pdf.status_code == 200
    texte = " ".join(p.extract_text() for p in PdfReader(io.BytesIO(pdf.content)).pages)
    assert "hausse prévue de plus de 3,5" in texte


def test_seuil_et_methode_en_mode_modele(client_connecte, base_archives):
    d = client_connecte.get("/api/v1/reunions/2026-12").json()
    assert d["etat"]["seuil_alerte_pct"] == 5.5
    assert "modèle" in d["etat"]["methode_intervalle"]
    trop_ancien = client_connecte.get("/api/v1/reunions/2027-06").json()
    assert trop_ancien["etat"]["seuil_alerte_pct"] is None and trop_ancien["etat"]["methode_intervalle"] is None


@pytest.mark.parametrize("dernier_prix", [0.0, None])
def test_ligne_reference_sans_dernier_prix(dernier_prix):
    marche = SimpleNamespace(market_id=1, nom="Test", region="Centre")
    p = SimpleNamespace(dernier_prix=dernier_prix, prevision=200.0, naive_corrigee=210.0,
                        borne_basse=180.0, borne_haute=220.0, alerte=False)
    calibration = {"h3": {"seuil": 0.035, "quantiles": {"mil": [-0.1, 0.1]}}}
    vide = Qualite(figees_24m=0, manquants_24m=0, suspects_24m=0)
    l = affichage._ligne(marche, "mil", p, 3, "2027-01", "2026-10", "reference", calibration, vide, False)
    assert l.prevision == 210.0 and l.variation_pct is None and l.alerte is False


# --- n° 5 : une réunion passée garde son bandeau ---

def test_reunion_passee_garde_son_bandeau(client_connecte, base_archives):
    avant = client_connecte.get("/api/v1/reunions/2026-12").json()
    assert avant["etat"]["etat"] == "suivi_insuffisant"
    _trois_mois_defavorables(base_archives)
    _publication_de_mars(base_archives)
    apres = client_connecte.get("/api/v1/reunions/2026-12").json()
    assert apres["etat"] == avant["etat"]
    assert apres["mois_origine"] == "2026-10"
    assert [l["prevision"] for l in apres["lignes"]] == [l["prevision"] for l in avant["lignes"]]
    # Les exports de l'ancienne réunion ne changent pas non plus.
    wb = load_workbook(io.BytesIO(client_connecte.get("/api/v1/exports/2026-12/liste.xlsx").content))
    infos = {r[0].value: r[1].value for r in wb["Informations"].iter_rows()}
    assert infos["État du suivi"] == avant["etat"]["message"]
    # La nouvelle réunion, elle, voit les trois mois défavorables.
    assert client_connecte.get("/api/v1/reunions/2027-03").json()["etat"]["etat"] == "reference"


def test_mois_arrive_apres_la_publication_ignore(base_archives):
    bd = base_archives
    _trois_mois_defavorables(bd)
    pub = _publication_de_mars(bd)
    assert len(confiance.avantages_mensuels(bd, avant=pub.publiee_le)) == 3
    assert len(confiance.avantages_mensuels(bd, avant=datetime(2027, 2, 10, tzinfo=UTC))) == 2
    assert confiance.avantages_mensuels(bd, avant=datetime(2026, 12, 20, tzinfo=UTC)) == []


# --- n° 13 : début du suivi explicite ---

def test_le_lot_final_n_entre_jamais_dans_le_suivi(client_connecte, base_archives):
    bd = base_archives
    assert confiance.DEBUT_SUIVI == "2026-11"
    # Publication fictive du lot final (origine 2026-07, cible 2026-10) publiée avant l'arrivée des prix.
    pub = Publication(publiee_le=datetime(2026, 8, 1, tzinfo=UTC), source="calcul", methode="modele",
                      mois_origine="2026-07")
    bd.add(pub)
    bd.flush()
    couples = bd.query(Prix).filter_by(mois="2026-10").filter(Prix.prix.is_not(None)).limit(5).all()
    for x in couples:
        bd.add(Prevision(publication_id=pub.id, market_id=x.market_id, cereale=x.cereale, horizon=3,
                         mois_cible="2026-10", dernier_prix=x.prix, prevision=x.prix + 50,
                         naive_corrigee=x.prix, naive=x.prix))
    bd.commit()
    assert all(m >= confiance.DEBUT_SUIVI for m, *_ in confiance.avantages_mensuels(bd))
    x = couples[0]
    passees = client_connecte.get(
        f"/api/v1/marches/{x.market_id}/previsions-passees", params={"cereale": x.cereale}).json()
    assert all(p["mois_cible"] >= confiance.DEBUT_SUIVI for p in passees)


# --- n° 7 : publier refuse une origine passée ---

def test_publier_refuse_une_origine_anterieure(bd):
    charger_donnees.charger(bd)
    with pytest.raises(predire.EntreeInvalide, match=r"antérieur au dernier mois publié \(2026-10\)"):
        publier.publier(bd, "2026-07")
    assert bd.query(Publication).count() == 0


# --- n° 14 : prévisions passées, arrivée au niveau du mois et sans doublon ---

def test_previsions_passees_sans_doublon_et_arrivee_du_mois(client_connecte, base_archives):
    bd = base_archives
    boromo = bd.query(Marche).filter_by(nom="Boromo").one()
    archive = _archive(bd, "2026-10")
    p = bd.query(Prevision).filter_by(publication_id=archive.id, market_id=boromo.market_id,
                                      cereale="mil").one()
    calcul = Publication(publiee_le=datetime(2026, 12, 11, tzinfo=UTC), source="calcul", methode="modele",
                         mois_origine="2026-10")
    bd.add(calcul)
    bd.flush()
    bd.add(Prevision(publication_id=calcul.id, market_id=boromo.market_id, cereale="mil", horizon=3,
                     mois_cible=p.mois_cible, dernier_prix=p.dernier_prix, prevision=p.prevision + 25,
                     naive_corrigee=p.naive_corrigee, naive=p.naive))
    bd.add(Prix(market_id=boromo.market_id, cereale="mil", mois=p.mois_cible, prix_brut=300.0, prix=300.0,
                charge_le=datetime(2027, 3, 1, tzinfo=UTC)))
    bd.commit()
    url = f"/api/v1/marches/{boromo.market_id}/previsions-passees?cereale=mil"
    r = [x for x in client_connecte.get(url).json() if x["mois_cible"] == p.mois_cible]
    assert len(r) == 1 and r[0]["prevision"] == pytest.approx(p.prevision)  # l'archive la plus ancienne
    # Un autre prix du même mois arrivé AVANT les publications : le mois entier est exclu (comme le bandeau).
    autre = bd.query(Marche).filter(Marche.market_id != boromo.market_id).first()
    bd.add(Prix(market_id=autre.market_id, cereale="mil", mois=p.mois_cible, prix_brut=200.0, prix=200.0,
                charge_le=datetime(2026, 12, 1, tzinfo=UTC)))
    bd.commit()
    assert all(x["mois_cible"] != p.mois_cible for x in client_connecte.get(url).json())


# --- n° 16 : typographie des messages du bandeau ---

def test_messages_du_bandeau_typographie():
    for message in (confiance.MESSAGE_SUIVI_INSUFFISANT, confiance.MESSAGE_REFERENCE, confiance.MESSAGE_TROP_ANCIEN):
        assert not re.search(r" [:;!?%]", message), message
    e = confiance.etat_depuis_avantages([-1.0, -2.0, -0.5], [20.0, 21.0, 22.0], [21.0, 23.0, 22.5])
    assert f"mois{NBSP}: 21,0{NBSP}FCFA/kg (référence{NBSP}: 22,2)" in e.message
    assert not re.search(r" [:;!?%]| FCFA", e.message)


# --- n° 17 : sélection d'un mois sans publication ---

def test_selection_d_un_mois_sans_publication(client_connecte, base_archives):
    mid = base_archives.query(Marche).filter_by(nom="Boromo").one().market_id
    r = client_connecte.put(f"/api/v1/selections/2026-06/{mid}/mil", json={"note": ""})
    assert r.status_code == 404
    assert r.json()["detail"] == "Aucune publication pour la réunion de 2026-06\u00a0: sélection impossible."
    assert client_connecte.put(f"/api/v1/selections/2026-12/{mid}/mil", json={"note": ""}).status_code == 200


# --- n° 18 : purge du journal des tentatives et des sessions ---

def test_purge_a_douze_mois(bd):
    compte = creer_compte_actif(bd, "purge@example.org")
    maintenant = datetime.now(UTC)
    bd.add_all([
        Tentative(type="connexion", ip="10.0.0.1", courriel="a@b.c", le=maintenant - timedelta(days=400)),
        Tentative(type="connexion", ip="10.0.0.2", courriel="a@b.c", le=maintenant - timedelta(days=30)),
        SessionCompte(compte_id=compte.id, empreinte_jeton="a" * 64, expire_le=maintenant - timedelta(days=1),
                      cree_le=maintenant - timedelta(days=8)),
        SessionCompte(compte_id=compte.id, empreinte_jeton="b" * 64, expire_le=maintenant + timedelta(days=1)),
        EntreeJournal(action="connexion_reussie", le=maintenant - timedelta(days=400)),
        EntreeJournal(action="connexion_reussie", le=maintenant - timedelta(days=30)),
    ])
    bd.commit()
    assert purger.purger(bd) == {"comptes_refuses": 0, "comptes_en_erreur": 0, "tentatives": 1, "sessions": 1,
                                 "journal": 1, "notifications": 0}
    assert [t.ip for t in bd.query(Tentative)] == ["10.0.0.2"]
    assert [s.empreinte_jeton for s in bd.query(SessionCompte)] == ["b" * 64]
