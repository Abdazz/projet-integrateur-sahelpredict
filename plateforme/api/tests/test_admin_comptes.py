"""Administration des comptes : service partagé, routes, garde-fous, suppression, ligne de commande."""
import json
import threading
from datetime import datetime, timezone

import pytest
from sqlalchemy import select

from conftest import connecter, courriels_recus, creer_compte_actif, vider_mailpit
from sahelapi import db, gestion_comptes
from sahelapi.confiance import NBSP
from sahelapi.modeles import (
    Compte, EntreeJournal, JetonReinitialisation, Marche, Selection, SessionCompte, Tentative,
)
from taches import comptes

URL = "/api/v1/admin/comptes"


def _admin(client, bd, courriel="admin@sp.org"):
    compte = creer_compte_actif(bd, courriel, role="administrateur", nom="Adam Min")
    assert connecter(client, courriel).status_code == 200
    return compte


def entrees(bd, action):
    bd.expire_all()
    return list(bd.execute(select(EntreeJournal).where(EntreeJournal.action == action)).scalars())


def test_lister_par_statut_et_recherche(client, bd):
    _admin(client, bd)
    creer_compte_actif(bd, "ana@ong.org", nom="Ana Diallo", organisation="Croix")
    creer_compte_actif(bd, "bob@ong.org", nom="Bob", statut="en_attente")
    creer_compte_actif(bd, "cle@ong.org", nom="Clé", statut="refuse")
    creer_compte_actif(bd, "dan@ong.org", nom="Dan", statut="desactive")
    dan = bd.execute(select(Compte).where(Compte.courriel == "dan@ong.org")).scalar_one()
    dan.suppression_demandee_le = datetime.now(timezone.utc)
    bd.commit()
    tout = client.get(URL).json()
    assert tout["total"] == 5 and tout["par_page"] == 25 and tout["page"] == 1
    assert tout["compteurs"] == {
        "en_attente": 1, "actif": 2, "desactive": 1, "refuse": 1, "suppression_demandee": 1,
    }
    e = {c["courriel"]: c for c in tout["elements"]}
    assert e["bob@ong.org"]["statut_libelle"] == "En attente"
    assert e["admin@sp.org"]["role_libelle"] == "Administrateur"
    assert e["cle@ong.org"]["statut_libelle"] == "Refusé" and e["dan@ong.org"]["statut_libelle"] == "Désactivé"
    assert "hash_mdp" not in json.dumps(tout)
    assert [c["courriel"] for c in client.get(URL + "?statut=en_attente").json()["elements"]] == ["bob@ong.org"]
    assert [c["courriel"] for c in client.get(URL + "?recherche=DIALLO").json()["elements"]] == ["ana@ong.org"]
    assert [c["courriel"] for c in client.get(URL + "?recherche=croix").json()["elements"]] == ["ana@ong.org"]
    assert client.get(URL + "?recherche=%25").json()["total"] == 0
    assert [c["courriel"] for c in client.get(URL + "?suppression_demandee=true").json()["elements"]] == ["dan@ong.org"]
    assert client.get(URL + "?suppression_demandee=false").json()["total"] == 4
    assert client.get(URL + "?statut=inconnu").status_code == 422
    assert client.get(URL + "?page=2").json()["elements"] == []


def test_valider_envoie_le_lien_et_journalise(client, bd):
    admin = _admin(client, bd)
    cible = creer_compte_actif(bd, "ana@ong.org", statut="en_attente")
    vider_mailpit()
    r = client.post(f"{URL}/{cible.id}/valider")
    assert r.status_code == 200 and r.json()["statut"] == "actif" and r.json()["valide_le"]
    texte = courriels_recus("ana@ong.org")[0]["Text"]
    assert "/reinitialiser?jeton=" in texte
    assert f"valable 72 heures{NBSP}:" in texte
    assert f"«{NBSP}Mot de passe oublié{NBSP}»" in texte
    e = entrees(bd, "compte_valide")
    assert len(e) == 1 and e[0].acteur_id == admin.id and e[0].cible == f"compte:{cible.id}"
    assert bd.query(JetonReinitialisation).filter_by(compte_id=cible.id).count() == 1
    assert client.post(f"{URL}/{cible.id}/valider").status_code == 409
    assert client.post(f"{URL}/9999/valider").json() == {"detail": "Compte inconnu"}


def test_refuser_avec_motif(client, bd):
    admin = _admin(client, bd)
    cible = creer_compte_actif(bd, "ana@ong.org", statut="en_attente")
    assert client.post(f"{URL}/{cible.id}/refuser", json={}).status_code == 422
    assert client.post(f"{URL}/{cible.id}/refuser", json={"motif": "  "}).status_code == 422
    assert client.post(f"{URL}/{cible.id}/refuser", json={"motif": "x" * 501}).status_code == 422
    for motif in ("a\tb", "a\x00b", "a\x7fb"):
        r = client.post(f"{URL}/{cible.id}/refuser", json={"motif": motif})
        assert r.status_code == 422
        assert r.json()["detail"][0]["msg"] == (
            "Le motif ne doit contenir aucun caractère de contrôle (hors retours à la ligne)."
        )
    r = client.post(f"{URL}/{cible.id}/refuser", json={"motif": "x" * 501})
    assert r.json()["detail"][0]["msg"] == "Le motif ne doit pas dépasser 500 caractères."
    assert client.post(f"{URL}/{cible.id}/refuser", json={"motif": " "}).json()["detail"][0]["msg"] == (
        "Indiquez le motif du refus."
    )
    vider_mailpit()
    r = client.post(f"{URL}/{cible.id}/refuser", json={"motif": "Organisation inconnue"})
    assert r.status_code == 200 and r.json()["statut"] == "refuse"
    assert r.json()["motif_refus"] == "Organisation inconnue" and r.json()["refuse_le"]
    texte = courriels_recus("ana@ong.org")[0]["Text"]
    assert f"Motif{NBSP}: Organisation inconnue" in texte
    e = entrees(bd, "compte_refuse")
    assert len(e) == 1 and e[0].acteur_id == admin.id


def test_refuser_motif_sur_plusieurs_lignes(client, bd):
    _admin(client, bd)
    cible = creer_compte_actif(bd, "ana@ong.org", statut="en_attente")
    vider_mailpit()
    motif = "Organisation inconnue.\r\nMerci de joindre une lettre de mission."
    r = client.post(f"{URL}/{cible.id}/refuser", json={"motif": motif})
    # Fins de ligne normalisées (\r\n devient \n) avant stockage et envoi.
    assert r.status_code == 200 and r.json()["motif_refus"] == motif.replace("\r\n", "\n")
    texte = courriels_recus("ana@ong.org")[0]["Text"]
    assert f"Motif{NBSP}: Organisation inconnue." in texte
    assert "Merci de joindre une lettre de mission." in texte


def test_service_refuser_accepte_les_retours_a_la_ligne(bd):
    cible = creer_compte_actif(bd, "ana@ong.org", statut="en_attente")
    assert gestion_comptes.refuser(bd, cible, "Ligne 1\nLigne 2").motif_refus == "Ligne 1\nLigne 2"
    autre = creer_compte_actif(bd, "bob@ong.org", statut="en_attente")
    with pytest.raises(gestion_comptes.ErreurCompte, match="caractère de contrôle"):
        gestion_comptes.refuser(bd, autre, "a\tb")


def test_desactiver_ferme_les_sessions_et_reactiver(client, bd):
    admin = _admin(client, bd)
    cible = creer_compte_actif(bd, "ana@ong.org")
    vue = client.__class__(client.app, headers={"Origin": "http://localhost:3000"})
    assert connecter(vue, "ana@ong.org").status_code == 200
    assert bd.query(SessionCompte).filter_by(compte_id=cible.id).count() == 1
    r = client.post(f"{URL}/{cible.id}/desactiver")
    assert r.status_code == 200 and r.json()["statut"] == "desactive"
    assert vue.get("/api/v1/moi").status_code == 401
    assert bd.query(SessionCompte).filter_by(compte_id=cible.id).count() == 0
    assert client.post(f"{URL}/{cible.id}/desactiver").status_code == 409
    assert client.post(f"{URL}/{cible.id}/reactiver").json()["statut"] == "actif"
    assert client.post(f"{URL}/{cible.id}/reactiver").status_code == 409
    assert [e.acteur_id for e in entrees(bd, "compte_desactive")] == [admin.id]
    assert len(entrees(bd, "compte_reactive")) == 1


def test_statut_inadapte_messages(client, bd):
    _admin(client, bd)
    attente = creer_compte_actif(bd, "att@ong.org", statut="en_attente")
    actif = creer_compte_actif(bd, "ana@ong.org")
    r = client.post(f"{URL}/{actif.id}/valider")
    assert r.status_code == 409
    assert r.json()["detail"] == f"Le compte ana@ong.org n'est pas en attente (statut{NBSP}: Actif)."
    assert client.post(f"{URL}/{attente.id}/desactiver").json()["detail"] == (
        f"Le compte att@ong.org n'est pas actif (statut{NBSP}: En attente)."
    )
    assert client.post(f"{URL}/{actif.id}/reactiver").json()["detail"] == (
        f"Le compte ana@ong.org n'est pas désactivé (statut{NBSP}: Actif)."
    )


def test_changer_role(client, bd):
    admin = _admin(client, bd)
    cible = creer_compte_actif(bd, "ana@ong.org")
    r = client.patch(f"{URL}/{cible.id}/role", json={"role": "administrateur"})
    assert r.status_code == 200 and r.json()["role"] == "administrateur"
    e = entrees(bd, "role_change")
    assert len(e) == 1 and e[0].acteur_id == admin.id
    assert e[0].details == {"avant": "utilisateur", "apres": "administrateur"}
    assert client.patch(f"{URL}/{cible.id}/role", json={"role": "roi"}).status_code == 422
    assert client.patch(f"{URL}/{cible.id}/role", json={"role": "utilisateur"}).json()["role"] == "utilisateur"
    assert len(entrees(bd, "role_change")) == 2


def test_pas_d_action_sur_soi(client, bd):
    admin = _admin(client, bd)
    creer_compte_actif(bd, "autre@sp.org", role="administrateur")
    r = client.patch(f"{URL}/{admin.id}/role", json={"role": "utilisateur"})
    assert r.status_code == 409
    assert r.json()["detail"] == "Vous ne pouvez pas retirer votre propre rôle d'administrateur."
    r = client.post(f"{URL}/{admin.id}/desactiver")
    assert (r.status_code, r.json()["detail"]) == (409, "Vous ne pouvez pas désactiver votre propre compte.")
    r = client.delete(f"{URL}/{admin.id}")
    assert (r.status_code, r.json()["detail"]) == (
        409, "Vous ne pouvez pas supprimer votre propre compte depuis l'administration.")
    bd.expire_all()
    assert bd.get(Compte, admin.id).role == "administrateur"
    assert not entrees(bd, "role_change") and not entrees(bd, "compte_desactive")


def test_supprimer_un_compte(client, bd):
    admin = _admin(client, bd)
    cible = creer_compte_actif(bd, "ana@ong.org", statut="desactive")
    cid = cible.id
    autre = creer_compte_actif(bd, "bob@ong.org")
    bd.add(Marche(market_id=1, nom="M", region="R", latitude=0, longitude=0))
    bd.flush()
    bd.add_all([Selection(compte_id=cid, mois_reunion="2026-12", market_id=1, cereale="mil"),
                Selection(compte_id=autre.id, mois_reunion="2026-12", market_id=1, cereale="mil")])
    bd.add_all([Tentative(type="connexion", courriel="ana@ong.org", ip="1.1.1.1"),
                Tentative(type="connexion", courriel="bob@ong.org", ip="1.1.1.1")])
    bd.commit()
    client.post("/api/v1/auth/connexion", json={"courriel": "ana@ong.org", "mot_de_passe": "faux-mot-de-passe-1"})
    bd.add(SessionCompte(compte_id=cid, empreinte_jeton="x" * 64,
                         expire_le=datetime(2099, 1, 1, tzinfo=timezone.utc)))
    bd.commit()
    assert any(e.details.get("courriel") == "ana@ong.org" for e in bd.query(EntreeJournal))
    r = client.delete(f"{URL}/{cid}")
    assert r.status_code == 204 and r.content == b""
    bd.expire_all()
    assert bd.get(Compte, cid) is None
    assert bd.query(Selection).filter_by(compte_id=cid).count() == 0
    assert bd.query(SessionCompte).filter_by(compte_id=cid).count() == 0
    assert bd.query(Tentative).filter_by(courriel="ana@ong.org").count() == 0
    assert bd.query(Tentative).filter_by(courriel="bob@ong.org").count() == 1
    assert bd.query(Selection).filter_by(compte_id=autre.id).count() == 1
    tout = json.dumps([[e.details, e.cible, e.ip] for e in bd.query(EntreeJournal)])
    assert "ana@ong.org" not in tout
    sortie = entrees(bd, "compte_supprime")
    assert len(sortie) == 1 and sortie[0].details == {} and sortie[0].cible == f"compte:{cid}"
    assert sortie[0].acteur_id == admin.id
    assert client.delete(f"{URL}/{cid}").status_code == 404


def test_suppression_possible_apres_demande(client, bd):
    _admin(client, bd)
    cible = creer_compte_actif(bd, "ana@ong.org")
    cible.suppression_demandee_le = datetime.now(timezone.utc)
    bd.commit()
    assert client.delete(f"{URL}/{cible.id}").status_code == 204


def test_suppression_refusee_pour_un_compte_actif_sans_demande(client, bd):
    _admin(client, bd)
    cible = creer_compte_actif(bd, "ana@ong.org")
    r = client.delete(f"{URL}/{cible.id}")
    assert r.status_code == 409
    assert r.json()["detail"] == (
        "Suppression possible seulement pour un compte refusé, désactivé ou dont la suppression a été demandée."
    )
    bd.expire_all()
    assert bd.get(Compte, cible.id) is not None and not entrees(bd, "compte_supprime")


def test_acteur_deche_perd_l_acces(client, bd):
    """Un acteur dont le rôle a changé pendant la requête reçoit 403 (relecture sous verrou)."""
    admin = _admin(client, bd)
    cible = creer_compte_actif(bd, "ana@ong.org", statut="en_attente")
    with pytest.raises(gestion_comptes.ActionInterdite, match="Accès réservé aux administrateurs"):
        gestion_comptes.valider(bd, cible, acteur_id=cible.id)
    bd.expire_all()
    assert bd.get(Compte, cible.id).statut == "en_attente" and admin.id != cible.id


def test_dernier_administrateur_protege(client, bd):
    seul = creer_compte_actif(bd, "admin@sp.org", role="administrateur")
    creer_compte_actif(bd, "ana@ong.org")
    connecter(client, "admin@sp.org")
    r = client.patch(f"/api/v1/admin/comptes/{seul.id}/role", json={"role": "utilisateur"})
    assert r.status_code == 409
    with pytest.raises(gestion_comptes.ActionInterdite, match="Au moins un administrateur actif"):
        gestion_comptes.desactiver(bd, seul)                     # ligne de commande, acteur nul
    with pytest.raises(gestion_comptes.ActionInterdite, match="Au moins un administrateur actif"):
        gestion_comptes.changer_role(bd, seul, "utilisateur")


def test_supprimer_garde_le_dernier_administrateur(bd):
    """Un administrateur actif dont la suppression a été demandée ne peut pas être supprimé s'il est le
    dernier ; il peut l'être dès qu'un autre administrateur actif existe."""
    seul = creer_compte_actif(bd, "admin@sp.org", role="administrateur")
    seul.suppression_demandee_le = datetime.now(timezone.utc)
    bd.commit()
    with pytest.raises(gestion_comptes.ActionInterdite, match="Au moins un administrateur actif"):
        gestion_comptes.supprimer(bd, seul)                      # ligne de commande, acteur nul
    bd.expire_all()
    assert bd.get(Compte, seul.id) is not None and entrees(bd, "compte_supprime") == []
    creer_compte_actif(bd, "autre@sp.org", role="administrateur")
    assert gestion_comptes.supprimer(bd, bd.get(Compte, seul.id)) == seul.id
    bd.expire_all()
    assert bd.get(Compte, seul.id) is None


def test_retrogradations_croisees_simultanees(bd):
    a = creer_compte_actif(bd, "a@sp.org", role="administrateur")
    b = creer_compte_actif(bd, "b@sp.org", role="administrateur")
    barriere = threading.Barrier(2)
    resultats: dict[str, object] = {}

    def retrograder(nom, acteur_id, cible_id):
        with db.SessionLocal() as s:
            cible = s.get(Compte, cible_id)
            barriere.wait()
            try:
                gestion_comptes.changer_role(s, cible, "utilisateur", acteur_id=acteur_id)
                resultats[nom] = "ok"
            except gestion_comptes.ActionInterdite as e:
                resultats[nom] = e

    fils = [threading.Thread(target=retrograder, args=("a", a.id, b.id)),
            threading.Thread(target=retrograder, args=("b", b.id, a.id))]
    [f.start() for f in fils]
    [f.join(timeout=30) for f in fils]
    assert sorted(resultats) == ["a", "b"]
    refus = [v for v in resultats.values() if isinstance(v, gestion_comptes.ActionInterdite)]
    assert len(refus) == 1 and [v for v in resultats.values() if v == "ok"] == ["ok"]
    assert "Accès réservé" in str(refus[0]) or "Au moins un administrateur" in str(refus[0])
    bd.expire_all()
    actifs = bd.query(Compte).filter_by(role="administrateur", statut="actif").count()
    assert actifs == 1


def test_cli_partage_le_service(bd, capsys):
    creer_compte_actif(bd, "b@ong.org", statut="en_attente")
    vider_mailpit()
    assert comptes.main(["refuser", "b@ong.org", "--motif", "Organisation inconnue"]) == 0
    c = bd.execute(select(Compte).where(Compte.courriel == "b@ong.org")).scalar_one()
    assert c.statut == "refuse" and c.motif_refus == "Organisation inconnue"
    e = entrees(bd, "compte_refuse")
    assert len(e) == 1 and e[0].acteur_id is None
    assert e[0].details == {"origine": "ligne_de_commande"}
    assert f"Motif{NBSP}: Organisation inconnue" in courriels_recus("b@ong.org")[0]["Text"]
    assert comptes.main(["supprimer", "b@ong.org"]) == 0
    assert bd.execute(select(Compte).where(Compte.courriel == "b@ong.org")).first() is None


def test_cli_reactiver_et_role(bd):
    creer_compte_actif(bd, "a@ong.org")
    assert comptes.main(["role", "a@ong.org", "administrateur"]) == 0
    assert comptes.main(["desactiver", "a@ong.org"]) == 1      # dernier administrateur actif
    creer_compte_actif(bd, "z@ong.org", role="administrateur")
    assert comptes.main(["desactiver", "a@ong.org"]) == 0
    assert comptes.main(["reactiver", "a@ong.org"]) == 0
    assert comptes.main(["reactiver", "a@ong.org"]) == 1
    assert comptes.main(["role", "absent@ong.org", "utilisateur"]) == 1


def test_cli_desactiver_un_compte_en_attente_refuse(bd, capsys):
    creer_compte_actif(bd, "att@ong.org", statut="en_attente")
    assert comptes.main(["desactiver", "att@ong.org"]) == 1
    assert "n'est pas actif" in capsys.readouterr().err
    bd.expire_all()
    assert bd.execute(select(Compte.statut).where(Compte.courriel == "att@ong.org")).scalar_one() == "en_attente"


def test_creer_courriel_invalide_et_doublon_concurrent(bd, monkeypatch):
    with pytest.raises(comptes.ErreurCompte, match="Courriel invalide"):
        comptes.creer(bd, "pas un courriel@x", "U", "O", "F", "mot-de-passe-12ch")
    with pytest.raises(comptes.ErreurCompte, match="Courriel invalide"):
        comptes.creer(bd, "a@b", "U", "O", "F", "mot-de-passe-12ch")
    assert comptes.ErreurCompte is gestion_comptes.ErreurCompte
    # Course : la vérification préalable ne voit rien, l'insertion échoue sur l'unicité.
    creer_compte_actif(bd, "dup@ong.org")
    class Vide:
        def first(self):
            return None
    reel = bd.execute

    def execute(requete, *a, **k):
        if "SELECT comptes.id" in str(requete) and "WHERE comptes.courriel" in str(requete):
            return Vide()
        return reel(requete, *a, **k)

    monkeypatch.setattr(bd, "execute", execute)
    with pytest.raises(comptes.ErreurCompte, match="existe déjà"):
        comptes.creer(bd, "dup@ong.org", "U", "O", "F", "mot-de-passe-12ch")
    monkeypatch.undo()
    assert bd.query(Compte).filter_by(courriel="dup@ong.org").count() == 1
