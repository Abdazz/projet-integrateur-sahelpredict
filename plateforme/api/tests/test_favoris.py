"""Lot 3, tâche 1 : marchés suivis, préférence de notification, migration 0005."""

import pytest
from sqlalchemy import create_engine, func, inspect, select, text

from sahelapi import gestion_comptes
from sahelapi.modeles import Compte, Favori, Marche, Notification, Publication
from tests.conftest import RACINE_API, connecter, creer_compte_actif

BASE = "/api/v1/favoris"


def _id(bd, nom="Boromo") -> int:
    return bd.query(Marche).filter(Marche.nom == nom).one().market_id


def test_favoris_vides_au_depart(client_connecte):
    assert client_connecte.get(BASE).json() == []


def test_put_idempotent_une_seule_ligne(client_connecte, base_archives):
    mid = _id(base_archives)
    r1 = client_connecte.put(f"{BASE}/{mid}")
    r2 = client_connecte.put(f"{BASE}/{mid}")
    assert r1.status_code == r2.status_code == 200
    assert set(r1.json()) == {"market_id", "marche", "region", "region_libelle", "cree_le"}
    assert r1.json()["marche"] == "Boromo" and r1.json()["cree_le"] == r2.json()["cree_le"]
    assert len(client_connecte.get(BASE).json()) == 1
    assert base_archives.scalar(select(func.count()).select_from(Favori)) == 1


def test_liste_triee_par_nom_et_libelle_de_region(client_connecte, base_archives):
    # Noms sans accent ni apostrophe, d'initiales distinctes : l'ordre ne dépend pas de la collation.
    for nom in ("Nouna", "Boromo", "Kaya"):
        assert client_connecte.put(f"{BASE}/{_id(base_archives, nom)}").status_code == 200
    noms = [f["marche"] for f in client_connecte.get(BASE).json()]
    assert noms == ["Boromo", "Kaya", "Nouna"]
    boucle = [f for f in client_connecte.get(BASE).json() if f["region"] == "Boucle Du Mouhoun"]
    assert boucle and all(f["region_libelle"] == "Boucle du Mouhoun" for f in boucle)


def test_delete_d_un_marche_non_suivi(client_connecte, base_archives):
    assert client_connecte.delete(f"{BASE}/{_id(base_archives)}").status_code == 204


def test_delete_retire_le_favori(client_connecte, base_archives):
    mid = _id(base_archives)
    client_connecte.put(f"{BASE}/{mid}")
    assert client_connecte.delete(f"{BASE}/{mid}").status_code == 204
    assert client_connecte.get(BASE).json() == []


def test_marche_hors_des_retenus(client_connecte, base_archives):
    for r in (client_connecte.put(f"{BASE}/999999"), client_connecte.delete(f"{BASE}/999999")):
        assert r.status_code == 404 and r.json()["detail"] == "Marché inconnu"


def test_sans_session(client):
    assert client.get(BASE).status_code == 401
    assert client.put(f"{BASE}/1").status_code == 401
    assert client.delete(f"{BASE}/1").status_code == 401


def test_favoris_strictement_personnels(client, bd, base_archives):
    creer_compte_actif(bd, "a@example.org")
    creer_compte_actif(bd, "b@example.org")
    connecter(client, "a@example.org")
    client.put(f"{BASE}/{_id(bd)}")
    client.cookies.clear()
    connecter(client, "b@example.org")
    assert client.get(BASE).json() == []


def test_preference_notification(client, bd):
    creer_compte_actif(bd, "p@example.org")
    connecter(client, "p@example.org")
    assert client.get("/api/v1/moi").json()["notifications_publication"] is False
    r = client.patch("/api/v1/moi", json={"notifications_publication": True})
    assert r.status_code == 200 and r.json()["notifications_publication"] is True
    assert client.get("/api/v1/moi").json()["notifications_publication"] is True
    # un autre champ ne touche pas à la préférence ; faux est bien pris en compte
    assert client.patch("/api/v1/moi", json={"theme": "sombre"}).json()["notifications_publication"] is True
    assert client.patch("/api/v1/moi", json={"notifications_publication": False}).json()[
        "notifications_publication"] is False


def _activees_le(bd, courriel):
    bd.expire_all()
    return bd.execute(select(Compte.notifications_activees_le).where(Compte.courriel == courriel)).scalar_one()


def test_preuve_du_consentement(client, bd):
    """Loi n° 037-2026/ALP : date (UTC) de l'activation conservée tant que la préférence reste vraie ;
    remise à nul à la désactivation ; une nouvelle activation donne une nouvelle date."""
    from datetime import datetime, timezone

    creer_compte_actif(bd, "p@example.org")
    connecter(client, "p@example.org")
    assert _activees_le(bd, "p@example.org") is None
    avant = datetime.now(timezone.utc)
    client.patch("/api/v1/moi", json={"notifications_publication": True})
    activee = _activees_le(bd, "p@example.org")
    assert activee is not None and avant <= activee <= datetime.now(timezone.utc)
    assert activee.utcoffset().total_seconds() == 0
    # Une nouvelle demande d'activation, ou un autre champ, garde la date du consentement.
    client.patch("/api/v1/moi", json={"notifications_publication": True})
    client.patch("/api/v1/moi", json={"theme": "sombre"})
    assert _activees_le(bd, "p@example.org") == activee
    assert "notifications_activees_le" not in client.get("/api/v1/moi").json()
    client.patch("/api/v1/moi", json={"notifications_publication": False})
    assert _activees_le(bd, "p@example.org") is None
    client.patch("/api/v1/moi", json={"notifications_publication": True})
    assert _activees_le(bd, "p@example.org") > activee
    assert "notifications_activees_le" not in client.get("/api/v1/moi").json()


def test_suppression_du_compte_emporte_favoris_et_notifications(bd, base_archives):
    compte = creer_compte_actif(bd, "s@example.org", statut="desactive")
    autre = creer_compte_actif(bd, "t@example.org")
    mid = _id(bd)
    pub = bd.query(Publication).first().id
    bd.add_all([Favori(compte_id=compte.id, market_id=mid), Favori(compte_id=autre.id, market_id=mid),
                Notification(publication_id=pub, compte_id=compte.id),
                Notification(publication_id=pub, compte_id=autre.id)])
    bd.commit()
    gestion_comptes.supprimer(bd, compte)
    assert [f.compte_id for f in bd.query(Favori)] == [autre.id]
    assert [n.compte_id for n in bd.query(Notification)] == [autre.id]


def test_suppression_en_sql_brut_cascade(bd, base_archives):
    compte = creer_compte_actif(bd, "u@example.org")
    pub = bd.query(Publication).first().id
    bd.add_all([Favori(compte_id=compte.id, market_id=_id(bd)),
                Notification(publication_id=pub, compte_id=compte.id)])
    bd.commit()
    bd.execute(text("DELETE FROM comptes WHERE id = :i"), {"i": compte.id})
    bd.commit()
    assert bd.scalar(select(func.count()).select_from(Favori)) == 0
    assert bd.scalar(select(func.count()).select_from(Notification)) == 0


def test_notification_unique_par_publication_et_compte(bd, base_archives):
    from sqlalchemy.exc import IntegrityError

    compte = creer_compte_actif(bd, "v@example.org")
    pub = bd.query(Publication).first().id
    bd.add(Notification(publication_id=pub, compte_id=compte.id))
    bd.commit()
    bd.add(Notification(publication_id=pub, compte_id=compte.id))
    with pytest.raises(IntegrityError):
        bd.commit()
    bd.rollback()
    bd.add(Notification(publication_id=pub, compte_id=compte.id + 1000, statut="envoyee"))  # compte inexistant
    with pytest.raises(IntegrityError):
        bd.commit()
    bd.rollback()
    # Couple (publication, compte) neuf : seule la contrainte CHECK du statut peut échouer.
    neuf = creer_compte_actif(bd, "v2@example.org")
    bd.add(Notification(publication_id=pub, compte_id=neuf.id, statut="inconnu"))
    with pytest.raises(IntegrityError, match="ck_notifications_statut"):
        bd.commit()


def test_nouveau_compte_sans_notification(bd):
    assert creer_compte_actif(bd, "w@example.org").notifications_publication is False


def test_migration_0007_montee_et_descente(monkeypatch):
    """0006 -> 0007 ajoute ``comptes.notifications_activees_le`` (nul pour les comptes existants : la date d'un
    consentement antérieur n'est pas connue) ; la descente la retire."""
    from alembic import command
    from alembic.config import Config
    from sqlalchemy.engine import make_url

    from sahelapi import config
    from tests.conftest import URL_TEST, base_de_test_valide

    nom = "sahelpredict_migration_test"
    url = make_url(URL_TEST).set(database=nom)
    assert base_de_test_valide(url.render_as_string(hide_password=False))
    admin = create_engine(make_url(URL_TEST).set(database="postgres"), isolation_level="AUTOCOMMIT")
    with admin.connect() as cx:
        cx.execute(text(f'DROP DATABASE IF EXISTS "{nom}"'))
        cx.execute(text(f'CREATE DATABASE "{nom}"'))
    monkeypatch.setenv("SAHELPREDICT_DATABASE_URL", url.render_as_string(hide_password=False))
    config.reglages.cache_clear()
    moteur = create_engine(url)
    try:
        cfg = Config(str(RACINE_API / "alembic.ini"))
        cfg.set_main_option("script_location", str(RACINE_API / "migrations"))
        command.upgrade(cfg, "0006")
        with moteur.begin() as cx:
            cx.execute(text(
                "INSERT INTO comptes (courriel, nom, organisation, fonction, motif, hash_mdp, role, statut,"
                " notifications_publication)"
                " VALUES ('a@example.org', 'A', 'O', 'F', 'M', 'x', 'utilisateur', 'actif', true)"))
        command.upgrade(cfg, "0007")
        with moteur.begin() as cx:
            colonnes = {c["name"]: c for c in inspect(cx).get_columns("comptes")}
            assert colonnes["notifications_activees_le"]["nullable"] is True
            assert colonnes["notifications_activees_le"]["type"].timezone is True
            assert cx.execute(text("SELECT notifications_activees_le FROM comptes")).scalar() is None
            cx.execute(text("UPDATE comptes SET notifications_activees_le = now()"))
        command.downgrade(cfg, "0006")
        with moteur.begin() as cx:
            assert "notifications_activees_le" not in {c["name"] for c in inspect(cx).get_columns("comptes")}
            assert cx.execute(text("SELECT notifications_publication FROM comptes")).scalar() is True
        command.upgrade(cfg, "0007")
        with moteur.begin() as cx:
            assert cx.execute(text("SELECT notifications_activees_le FROM comptes")).scalar() is None
    finally:
        moteur.dispose()
        config.reglages.cache_clear()
        with admin.connect() as cx:
            cx.execute(text(f'DROP DATABASE IF EXISTS "{nom}" WITH (FORCE)'))
        admin.dispose()


def test_migration_0005_montee_et_descente(monkeypatch):
    """0004 -> 0005 crée favoris, notifications et la colonne (comptes existants à faux) ; la descente les retire."""
    from alembic import command
    from alembic.config import Config
    from sqlalchemy.engine import make_url

    from sahelapi import config
    from tests.conftest import URL_TEST, base_de_test_valide

    nom = "sahelpredict_migration_test"
    url = make_url(URL_TEST).set(database=nom)
    assert base_de_test_valide(url.render_as_string(hide_password=False))
    admin = create_engine(make_url(URL_TEST).set(database="postgres"), isolation_level="AUTOCOMMIT")
    with admin.connect() as cx:
        cx.execute(text(f'DROP DATABASE IF EXISTS "{nom}"'))
        cx.execute(text(f'CREATE DATABASE "{nom}"'))
    monkeypatch.setenv("SAHELPREDICT_DATABASE_URL", url.render_as_string(hide_password=False))
    config.reglages.cache_clear()
    moteur = create_engine(url)
    try:
        cfg = Config(str(RACINE_API / "alembic.ini"))
        cfg.set_main_option("script_location", str(RACINE_API / "migrations"))
        command.upgrade(cfg, "0004")
        with moteur.begin() as cx:
            cx.execute(text("INSERT INTO marches VALUES (1, 'Kaya', 'Centre-Nord', 13.0, -1.0)"))
            cx.execute(text(
                "INSERT INTO comptes (courriel, nom, organisation, fonction, motif, hash_mdp, role, statut)"
                " VALUES ('a@example.org', 'A', 'O', 'F', 'M', 'x', 'administrateur', 'actif')"))
            cx.execute(text(
                "INSERT INTO publications (id, source, methode, mois_origine)"
                " VALUES (1, 'archive', 'modele', '2026-08')"))
        command.upgrade(cfg, "0005")
        with moteur.begin() as cx:
            assert {"favoris", "notifications"} <= set(inspect(cx).get_table_names())
            assert cx.execute(text("SELECT notifications_publication FROM comptes")).scalar() is False
            cx.execute(text("INSERT INTO favoris (compte_id, market_id) VALUES (1, 1)"))
            cx.execute(text("INSERT INTO notifications (publication_id, compte_id) VALUES (1, 1)"))
            ligne = cx.execute(text("SELECT statut, tentatives, hash_jeton FROM notifications")).one()
            assert tuple(ligne) == ("en_attente", 0, None)
            cx.execute(text("DELETE FROM comptes WHERE id = 1"))
            assert cx.execute(text("SELECT count(*) FROM favoris")).scalar() == 0
            assert cx.execute(text("SELECT count(*) FROM notifications")).scalar() == 0
            noms = {c["name"] for c in inspect(cx).get_unique_constraints("notifications")}
            assert noms == {"uq_notifications_hash_jeton", "uq_notifications_publication_compte"}
        command.downgrade(cfg, "0004")
        with moteur.begin() as cx:
            assert not {"favoris", "notifications"} & set(inspect(cx).get_table_names())
            assert "notifications_publication" not in {c["name"] for c in inspect(cx).get_columns("comptes")}
    finally:
        moteur.dispose()
        config.reglages.cache_clear()
        with admin.connect() as cx:
            cx.execute(text(f'DROP DATABASE IF EXISTS "{nom}" WITH (FORCE)'))
        admin.dispose()
