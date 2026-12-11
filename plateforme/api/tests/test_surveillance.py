"""Surveillance du modèle (cinq indicateurs de docs/surveillance.md) et vue d'ensemble de l'administration."""
from datetime import datetime

from conftest import connecter, creer_compte_actif
from sahelapi import affichage, surveillance
from sahelapi.confiance import NBSP
from sahelapi.modeles import Publication, Travail
from sahelapi.schemas import EtatSortie
from sahelapi.surveillance import indicateurs
from sahelapi.suivi import Alertes, MoisSuivi
from semis_suivi import UTC, semer_suivi

CODES = ["erreur_modele", "avantage", "calibration", "qualite_donnees", "derive"]


def mois(mae=20.0, avantage=-1.0, couverture=80.0, cas=100, cible="2026-11", cas_bornes=None):
    return MoisSuivi(cas=cas, mae_modele=mae, mae_reference=mae - avantage, avantage=avantage,
                     couverture_pct=couverture, alertes=Alertes(), mois_cible=cible,
                     cas_bornes=cas if cas_bornes is None else cas_bornes)


def par_code(liste):
    return {i.code: i for i in liste}


def controle(code, niveau, message="Message.", valeur=None):
    return {"code": code, "libelle": code, "niveau": niveau, "message": message, "details": [], "valeur": valeur}


def test_indicateurs_sans_suivi():
    liste = indicateurs([], None)
    assert [i.code for i in liste] == CODES
    assert all(i.statut == "indisponible" and i.statut_libelle == "Pas encore mesurable" and i.valeur is None
               for i in liste)
    assert all(i.nom and i.calcul and i.seuil and i.action and i.valeur_texte for i in liste)


def test_erreur_modele():
    a = par_code(indicateurs([mois(mae=m, cible=f"2026-{n}") for m, n in ((31.0, 11), (32.0, 12), (33.0, 10))], None))
    assert a["erreur_modele"].statut == "alerte" and a["erreur_modele"].valeur == 32.0
    assert a["erreur_modele"].statut_libelle == "Seuil franchi"
    b = par_code(indicateurs([mois(mae=m, cible=f"2026-1{n}") for n, m in enumerate((20.0, 21.0, 22.0))], None))
    assert b["erreur_modele"].statut == "ok" and b["erreur_modele"].valeur == 21.0
    assert b["erreur_modele"].statut_libelle == "Normal"
    # Seuil strict : exactement 30 n'est pas une alerte.
    assert par_code(indicateurs([mois(mae=30.0)], None))["erreur_modele"].statut == "ok"


def test_erreur_modele_ne_garde_que_les_trois_derniers_mois():
    liste = [mois(mae=100.0, cible="2026-11"), mois(mae=10.0, cible="2026-12"), mois(mae=20.0, cible="2027-01"),
             mois(mae=30.0, cible="2027-02")]
    assert par_code(indicateurs(liste, None))["erreur_modele"].valeur == 20.0


def test_avantage():
    def avec(*valeurs):
        return par_code(indicateurs([mois(avantage=v, cible=f"2026-1{n}") for n, v in enumerate(valeurs)], None))["avantage"]
    assert avec(0.1, 0.2, 0.3).statut == "alerte" and abs(avec(0.1, 0.2, 0.3).valeur - 0.2) < 1e-9
    assert avec(-0.1, 0.2, 0.3).statut == "ok"
    assert avec(0.1, 0.2).statut == "indisponible"
    assert avec(0.0, 0.2, 0.3).statut == "ok"  # nul : pas positif


def test_calibration():
    liste = [mois(couverture=c, cible=f"2026-1{n}") for n, c in enumerate((60.0, 62.0, 64.0))]
    c = par_code(indicateurs(liste, None))["calibration"]
    assert c.statut == "alerte" and c.valeur == 62.0
    assert par_code(indicateurs([mois(couverture=96.0)], None))["calibration"].statut == "alerte"
    assert par_code(indicateurs([mois(couverture=80.0)], None))["calibration"].statut == "ok"
    assert par_code(indicateurs([mois(couverture=65.0), mois(couverture=95.0, cible="2026-12")], None))["calibration"].statut == "ok"
    # Pondération par les cas : 100 cas à 60 %, 300 cas à 80 % -> 75 %.
    ponderee = [mois(couverture=60.0, cas=100, cible="2026-11"), mois(couverture=80.0, cas=300, cible="2026-12")]
    assert par_code(indicateurs(ponderee, None))["calibration"].valeur == 75.0


def test_qualite_et_derive():
    rapport = {"niveau": "attention", "controles": [
        controle("valeurs_figees", "attention"), controle("sans_prix", "ok"), controle("retard", "ok"),
        controle("derive", "attention", "Dérive.", valeur=12.5)]}
    a = par_code(indicateurs([], rapport))
    assert a["qualite_donnees"].statut == "alerte" and a["derive"].statut == "alerte" and a["derive"].valeur == 12.5
    assert a["erreur_modele"].statut == "indisponible"
    propre = {"niveau": "ok", "controles": [
        controle("valeurs_figees", "ok"), controle("sans_prix", "ok"), controle("retard", "ok"),
        controle("derive", "ok", "Dérive.", valeur=10.0)]}
    b = par_code(indicateurs([], propre))
    assert b["qualite_donnees"].statut == "ok" and b["derive"].statut == "ok" and b["derive"].valeur == 10.0
    retard = {"niveau": "attention", "controles": [controle("retard", "attention")]}
    assert par_code(indicateurs([], retard))["qualite_donnees"].statut == "alerte"
    # Repli : rapport enregistré avant l'ajout du champ « valeur » (part lue dans le message).
    ancien = {"niveau": "attention", "controles": [
        {"code": "derive", "niveau": "attention", "message": f"12,5{NBSP}% des lignes sortent.", "details": []}]}
    assert par_code(indicateurs([], ancien))["derive"].valeur == 12.5
    assert par_code(indicateurs([], {"niveau": "ok"}))["derive"].statut == "indisponible"
    non_evaluable = {"niveau": "attention", "controles": [controle("derive", "attention", "Dérive non évaluable.")]}
    assert par_code(indicateurs([], non_evaluable))["derive"].statut == "indisponible"


def test_calibration_ponderee_par_les_lignes_bornees():
    # Les cas comparés (cas) et les lignes bornées (cas_bornes) diffèrent : seule la base bornée pèse.
    liste = [mois(couverture=60.0, cas=300, cas_bornes=100, cible="2026-11"),
             mois(couverture=80.0, cas=100, cas_bornes=300, cible="2026-12"),
             mois(couverture=99.0, cas=50, cas_bornes=0, cible="2027-01")]
    c = par_code(indicateurs(liste, None))["calibration"]
    assert c.valeur == 75.0 and c.valeur_texte == f"75,0{NBSP}% (2{NBSP}mois)"


def test_fenetre_de_trois_mois_pour_avantage_et_calibration():
    liste = [mois(avantage=0.5, couverture=10.0, cible="2026-11"),  # hors fenêtre
             mois(avantage=-0.2, couverture=70.0, cible="2026-12"),
             mois(avantage=0.2, couverture=80.0, cible="2027-01"),
             mois(avantage=0.3, couverture=90.0, cible="2027-02")]
    a = par_code(indicateurs(liste, None))
    assert a["avantage"].statut == "ok"  # -0,2 dans la fenêtre : pas trois positifs de suite
    assert a["calibration"].valeur == 80.0 and a["calibration"].statut == "ok"
    assert a["calibration"].valeur_texte == f"80,0{NBSP}%"  # fenêtre pleine : pas de mention de mois


def test_mois_utilises_affiches_quand_la_fenetre_est_incomplete():
    a = par_code(indicateurs([mois(mae=32.0)], None))
    assert a["erreur_modele"].valeur_texte == f"32,0{NBSP}FCFA/kg (1{NBSP}mois)"
    b = par_code(indicateurs([mois(mae=m, cible=f"2026-1{n}") for n, m in enumerate((10.0, 20.0))], None))
    assert b["erreur_modele"].valeur_texte == f"15,0{NBSP}FCFA/kg (2{NBSP}mois)"


def test_textes_en_typographie_francaise():
    for i in indicateurs([mois()], {"niveau": "ok", "controles": []}):
        for texte in (i.nom, i.calcul, i.seuil, i.action, i.valeur_texte):
            assert chr(0x2013) not in texte and chr(0x2014) not in texte
            for signe in (":", ";", "%"):
                assert f" {signe}" not in texte, texte
            assert " FCFA" not in texte and "« " not in texte and " »" not in texte, texte
    a = par_code(indicateurs([mois(mae=21.5)], None))
    assert a["erreur_modele"].valeur_texte == f"21,5{NBSP}FCFA/kg (1{NBSP}mois)"
    assert a["erreur_modele"].seuil.startswith(f"plus de 30{NBSP}FCFA/kg")


def test_route_surveillance_et_apercu(client, bd, monkeypatch):
    monkeypatch.setattr(affichage, "mois_reunion_courant", lambda: "2026-10")
    creer_compte_actif(bd, "admin@example.org", role="administrateur")
    creer_compte_actif(bd, "attente@example.org", statut="en_attente")
    creer_compte_actif(bd, "attente2@example.org", statut="en_attente")
    creer_compte_actif(bd, "simple@example.org")
    semer_suivi(bd)
    assert client.get("/api/v1/admin/surveillance").status_code == 401
    assert client.get("/api/v1/admin/apercu").status_code == 401
    assert connecter(client, "simple@example.org").status_code == 200
    assert client.get("/api/v1/admin/surveillance").status_code == 403
    assert client.get("/api/v1/admin/apercu").status_code == 403
    client.post("/api/v1/auth/deconnexion")
    assert connecter(client, "admin@example.org").status_code == 200

    s = client.get("/api/v1/admin/surveillance").json()
    assert [i["code"] for i in s["indicateurs"]] == CODES
    ind = {i["code"]: i for i in s["indicateurs"]}
    assert ind["erreur_modele"]["valeur"] == 15.0 and ind["erreur_modele"]["statut"] == "ok"
    assert ind["avantage"]["statut"] == "indisponible" and ind["derive"]["statut"] == "indisponible"
    assert s["mois_reunion"] == "2026-10"
    assert s["rapport"] is None and s["rapport_publication_id"] is None
    assert s["cereales"] == {"mil": "mil", "sorgho": "sorgho", "mais": "maïs"}  # libellés pour le rapport
    attendu = EtatSortie.model_validate(affichage.etat_reunion_courante(bd)).model_dump()
    assert s["bandeau"] == attendu

    a = client.get("/api/v1/admin/apercu").json()
    assert a["demandes_en_attente"] == 2 and a["suppressions_demandees"] == 0
    assert a["derniere_publication"]["statut"] == "publiee"
    assert a["brouillon"] is None and a["travail_en_cours"] is None
    assert a["mois_reunion"] == "2026-10"
    assert a["bandeau"] == attendu


def test_rapport_de_la_derniere_publication_qui_en_a_un(client, bd):
    creer_compte_actif(bd, "admin@example.org", role="administrateur")
    ancienne = semer_suivi(bd, publiee_le=datetime(2026, 12, 3, tzinfo=UTC))
    recente = semer_suivi(bd, publiee_le=datetime(2026, 12, 10, tzinfo=UTC), mois_cible="2026-12")
    rapport = {"niveau": "attention", "controles": [
        controle("valeurs_figees", "attention", "Nouvelles suites figées."),
        controle("derive", "ok", f"3,0{NBSP}% des lignes de l'origine 2026-11 hors de l'intervalle.")]}
    etapes = [{"code": "controles", "statut": "ok", "resultat": rapport}]
    bd.add(Travail(type="preparation_publication", statut="termine", source="fichier", etapes=etapes,
                   publication_id=ancienne.id))
    bd.commit()
    assert recente.id != ancienne.id
    assert connecter(client, "admin@example.org").status_code == 200
    s = client.get("/api/v1/admin/surveillance").json()
    assert s["rapport_publication_id"] == ancienne.id and s["rapport"]["niveau"] == "attention"
    ind = {i["code"]: i for i in s["indicateurs"]}
    assert ind["qualite_donnees"]["statut"] == "alerte" and ind["derive"]["valeur"] == 3.0
    a = client.get("/api/v1/admin/apercu").json()
    assert a["derniere_publication"]["id"] == recente.id


def test_apercu_brouillon_travail_et_suppressions(client, bd):
    creer_compte_actif(bd, "admin@example.org", role="administrateur")
    partant = creer_compte_actif(bd, "partant@example.org")
    partant.suppression_demandee_le = datetime(2026, 12, 1, tzinfo=UTC)
    bd.commit()
    semer_suivi(bd, statut="brouillon")
    bd.add(Travail(type="preparation_publication", statut="en_cours", source="fichier", etapes=[]))
    bd.commit()
    assert connecter(client, "admin@example.org").status_code == 200
    a = client.get("/api/v1/admin/apercu").json()
    assert a["suppressions_demandees"] == 1 and a["demandes_en_attente"] == 0
    assert a["brouillon"]["statut"] == "brouillon" and a["derniere_publication"] is None
    assert a["travail_en_cours"]["id"] and a["travail_en_cours"]["statut"] in ("en_cours", "echec")


def test_etat_reunion_courante_reutilise_la_logique_du_bandeau(bd, monkeypatch):
    monkeypatch.setattr(affichage, "mois_reunion_courant", lambda: "2026-11")
    assert affichage.etat_reunion_courante(bd).etat == "donnees_trop_anciennes"  # aucun prix publié
    semer_suivi(bd)  # prix de 2026-11 chargés : h = 1 pour la réunion de 2026-11, publication visant 2026-11
    assert affichage.etat_reunion_courante(bd) is None  # aucune publication pour la cible 2026-12
    monkeypatch.setattr(affichage, "mois_reunion_courant", lambda: "2026-10")
    etat = affichage.etat_reunion_courante(bd)
    publication = bd.query(Publication).one()
    assert etat is not None and etat.etat == affichage.confiance.etat_reunion(
        bd, affichage.horizon_de_publication(publication, "2026-10"), avant=publication.publiee_le).etat


def test_pas_de_constante_morte_ni_d_import_prive():
    """``RETARD_MAX`` n'existe plus (le seuil est ``controles_qualite.HORIZON_BLOQUE``) et la route de
    surveillance n'importe aucune fonction privée d'un autre module."""
    import ast
    import inspect

    from sahelapi.routes import admin_publications, admin_surveillance

    assert not hasattr(surveillance, "RETARD_MAX")
    arbre = ast.parse(inspect.getsource(admin_surveillance))
    importes = [a.name for n in ast.walk(arbre) if isinstance(n, ast.ImportFrom) for a in n.names]
    assert not [nom for nom in importes if nom.startswith("_")]
    assert callable(admin_publications.publications_admin) and callable(admin_publications.travail_sortie)
