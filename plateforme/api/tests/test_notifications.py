"""Lot 3, tâche 2 : notification des publications (préparation, contenu, envoi, désabonnement, purge).

Le serveur SMTP est simulé (``courriel.envoyer`` remplacé) : aucun courriel ne part.
"""
import hashlib
import logging
import re
import threading
import time
from datetime import datetime, timedelta, timezone

import pytest
from sqlalchemy import inspect, select, text

from sahelapi import affichage, confiance, courriel, db, gestion_comptes, notifications, publications
from sahelapi.confiance import NBSP, EtatConfiance
from sahelapi.config import reglages
from sahelapi.exports.contexte import de_mois
from sahelapi.modeles import (
    Compte, EntreeJournal, Favori, Marche, Notification, Prevision, Prix, Publication, Tentative,
)
from sahelapi.notifications import BilanEnvoi
from sahelapi.schemas import controler_motif_refus
from taches import envoyer_notifications, purger
from tests.conftest import brouillon_synthetique, connecter, creer_compte_actif
from tests.semis_suivi import semer_suivi

UTC = timezone.utc
URL_PUBLIER = "/api/v1/admin/publications/{}/publier"
URL_DESABONNEMENT = "/api/v1/notifications/desabonnement"
SUJET = f"SahelPredict{NBSP}: prévisions publiées pour la réunion de janvier 2027"
INTERVALLE = f"Chaque prévision est affichée sur la plateforme avec son intervalle à 80{NBSP}%."
MSG_DESABONNEMENT = ("Vous ne recevrez plus de courriel à chaque publication. "
                     "Vous pouvez les réactiver depuis la page Compte.")


# --- Aides ---

@pytest.fixture
def boite(monkeypatch):
    """SMTP simulé : chaque envoi est enregistré (destinataire, sujet, texte)."""
    envois = Boite()
    verrou = threading.Lock()

    def envoyer(destinataire, sujet, texte, entetes=None):
        with verrou:
            envois.append((destinataire, sujet, texte))
            envois.entetes.append(dict(entetes or {}))

    monkeypatch.setattr(courriel, "envoyer", envoyer)
    return envois


class Boite(list):
    """Envois (destinataire, sujet, texte) ; ``entetes`` : en-têtes supplémentaires, dans le même ordre."""

    def __init__(self):
        super().__init__()
        self.entetes = []


@pytest.fixture
def regler(monkeypatch):
    """Change des réglages par l'environnement le temps d'un test : ``regler(url_web="https://...")``."""
    from sahelapi import config

    def changer(**valeurs):
        for cle, valeur in valeurs.items():
            monkeypatch.setenv(f"SAHELPREDICT_{cle.upper()}", valeur)
        config.reglages.cache_clear()

    yield changer
    config.reglages.cache_clear()


def _admin(bd, courriel_="admin@sp.org"):
    return creer_compte_actif(bd, courriel_, role="administrateur", nom="Adam Min")


def _abonne(bd, adresse, statut="actif", nom="Ana Test", abonne=True):
    compte = creer_compte_actif(bd, adresse, statut=statut, nom=nom)
    compte.notifications_publication = abonne
    bd.commit()
    return compte


def _id(bd, nom):
    return bd.execute(select(Marche.market_id).where(Marche.nom == nom)).scalar_one()


def _regler(bd, publication, noms, facteurs):
    """Prévisions h = 3 de ``publication`` pour les marchés ``noms`` : prévision = dernier prix × facteur
    et alerte du modèle fixées par céréale (``facteurs`` : céréale -> (facteur, alerte))."""
    ids = [_id(bd, n) for n in noms]
    for p in bd.execute(select(Prevision).where(Prevision.publication_id == publication.id,
                                                Prevision.horizon == 3, Prevision.market_id.in_(ids))).scalars():
        facteur, alerte = facteurs[p.cereale]
        p.prevision = p.borne_basse = p.borne_haute = p.dernier_prix * facteur
        p.alerte = alerte
    bd.commit()


def _publier(bd, brouillon, admin):
    return publications.publier(bd, brouillon.id, admin.id, acquittement=False, ip=None)


def _lignes_notification(bd, publication_id=None):
    bd.expire_all()
    requete = select(Notification).order_by(Notification.id)
    if publication_id is not None:
        requete = requete.where(Notification.publication_id == publication_id)
    return list(bd.execute(requete).scalars())


def _jeton(texte):
    return re.search(r"/desabonnement\?jeton=(\S+)", texte).group(1)


def _suivre(bd, compte, *noms):
    for n in noms:
        bd.add(Favori(compte_id=compte.id, market_id=_id(bd, n)))
    bd.commit()


# --- Préparation dans la transaction de « Publier » ---

def test_publier_prepare_une_ligne_par_abonne_actif(client, base_archives, tmp_path, boite):
    bd = base_archives
    _admin(bd)
    abonne = _abonne(bd, "abonne@ong.org")
    _abonne(bd, "simple@ong.org", abonne=False)
    _abonne(bd, "desactive@ong.org", statut="desactive")
    _abonne(bd, "attente@ong.org", statut="en_attente")
    pub = brouillon_synthetique(bd, tmp_path)
    assert connecter(client, "admin@sp.org").status_code == 200

    r = client.post(URL_PUBLIER.format(pub.id), json={"acquittement": False})

    assert r.status_code == 200 and r.json()["statut"] == "publiee"
    (ligne,) = _lignes_notification(bd)
    assert (ligne.publication_id, ligne.compte_id) == (pub.id, abonne.id)
    (entree,) = bd.execute(select(EntreeJournal).where(EntreeJournal.action == "publication_publiee")).scalars()
    assert entree.details["notifications"] == 1
    # Tâche de fond de la route (exécutée après la réponse) : un seul courriel, à l'abonné actif.
    assert [(d, s) for d, s, _ in boite] == [("abonne@ong.org", SUJET)]
    assert ligne.statut == "envoyee"


def test_publier_echoue_aucune_notification(client, base_archives, tmp_path, boite):
    bd = base_archives
    _admin(bd)
    _abonne(bd, "abonne@ong.org")
    pub = brouillon_synthetique(bd, tmp_path, rapport_niveau="bloquant")
    assert connecter(client, "admin@sp.org").status_code == 200
    r = client.post(URL_PUBLIER.format(pub.id), json={"acquittement": True})
    assert r.status_code == 409
    assert _lignes_notification(bd) == [] and boite == []


# --- Contenu du courriel ---

@pytest.fixture
def publiee_avec_suivis(base_archives, tmp_path):
    """Publication d'origine 2026-11 (réunion de janvier 2027) ; Boromo, Kaya et Nouna : mil +20 %
    (risque), maïs +10 % (risque), sorgho +1 % (sans risque) ; les autres marchés gardent 9999 (risque)."""
    bd = base_archives
    admin = _admin(bd)
    analyste = _abonne(bd, "ana@ong.org", nom="Awa Ouédraogo")
    brouillon = brouillon_synthetique(bd, tmp_path)
    _regler(bd, brouillon, ("Boromo", "Kaya", "Nouna"),
            {"mil": (1.20, True), "mais": (1.10, True), "sorgho": (1.01, False)})
    return _publier(bd, brouillon, admin), analyste


def test_contenu_avec_marches_suivis(base_archives, publiee_avec_suivis):
    bd = base_archives
    pub, analyste = publiee_avec_suivis
    _suivre(bd, analyste, "Nouna", "Kaya", "Boromo")
    url = reglages().url_web

    sujet, texte = notifications.contenu(bd, pub, analyste, "JETON-TEST")

    assert sujet == SUJET
    assert texte.startswith("Bonjour Awa Ouédraogo,\n\n")
    assert ("Les prévisions de SahelPredict pour la réunion de janvier 2027 sont publiées.\n"
            "Prévisions à 3 mois, à partir des prix de novembre 2026 (dernier mois publié).") in texte
    assert confiance.MESSAGE_SUIVI_INSUFFISANT in texte  # message du bandeau de la réunion
    assert f"Risque de hausse{NBSP}: hausse prévue de plus de 5,5{NBSP}%." in texte  # seuil du modèle (h3)
    attendu = "\n".join([
        f"6 risques de hausse sur vos 3 marchés suivis{NBSP}:",
        f"- Boromo (Boucle du Mouhoun), mil{NBSP}: +20,0{NBSP}% prévu à 3 mois",
        f"- Kaya (Centre-Nord), mil{NBSP}: +20,0{NBSP}% prévu à 3 mois",
        f"- Nouna (Boucle du Mouhoun), mil{NBSP}: +20,0{NBSP}% prévu à 3 mois",
        f"- Boromo (Boucle du Mouhoun), maïs{NBSP}: +10,0{NBSP}% prévu à 3 mois",
        f"- Kaya (Centre-Nord), maïs{NBSP}: +10,0{NBSP}% prévu à 3 mois",
        f"- Nouna (Boucle du Mouhoun), maïs{NBSP}: +10,0{NBSP}% prévu à 3 mois",
    ])
    assert attendu + "\n\n" + INTERVALLE + "\n\n" in texte  # honnêteté : l'intervalle est sur la page
    assert "sorgho" not in texte and "Dano" not in texte  # ni ligne sans risque, ni marché non suivi
    assert f"Consulter la réunion{NBSP}: {url}/?reunion=2027-01" in texte
    assert "L'outil éclaire la décision, il ne la prend pas." in texte
    assert f"Données{NBSP}: PAM (WFP), licence CC BY-IGO" in texte
    assert f"Ne plus recevoir ces courriels{NBSP}: {url}/desabonnement?jeton=JETON-TEST" in texte
    # L'alerte s'écrit « risque de hausse » ; « hausse prévue » ne figure que dans la règle d'alerte.
    assert not re.search(r"(?<!risque de )(?<!risques de )(?<!Risque de )hausse(?! prévue)", texte)
    assert chr(0x2013) not in texte + sujet and chr(0x2014) not in texte + sujet


def test_contenu_un_seul_marche_suivi(base_archives, publiee_avec_suivis):
    bd = base_archives
    pub, analyste = publiee_avec_suivis
    _suivre(bd, analyste, "Kaya")
    texte = notifications.contenu(bd, pub, analyste, "J")[1]
    assert f"2 risques de hausse sur votre marché suivi{NBSP}:" in texte


@pytest.mark.parametrize("suivis, phrase", [
    (("Kaya",), "Aucun risque de hausse sur votre marché suivi."),
    (("Kaya", "Boromo"), "Aucun risque de hausse sur vos 2 marchés suivis."),
])
def test_contenu_aucun_risque_sur_les_marches_suivis(base_archives, tmp_path, suivis, phrase):
    """Même formulation que la carte « Vos marchés suivis » de l'accueil (``phraseRisquesSuivis``)."""
    bd = base_archives
    admin, analyste = _admin(bd), _abonne(bd, "ana@ong.org")
    brouillon = brouillon_synthetique(bd, tmp_path)
    _regler(bd, brouillon, ("Kaya", "Boromo"), {c: (1.01, False) for c in ("mil", "sorgho", "mais")})
    pub = _publier(bd, brouillon, admin)
    _suivre(bd, analyste, *suivis)
    texte = notifications.contenu(bd, pub, analyste, "J")[1]
    assert f"\n\n{phrase}\n\n" in texte and "prévu à" not in texte


def test_contenu_sans_marche_suivi(base_archives, publiee_avec_suivis):
    bd = base_archives
    pub, analyste = publiee_avec_suivis
    texte = notifications.contenu(bd, pub, analyste, "J")[1]
    # 120 lignes : 111 à 9999 (risque) + 9 réglées dont 6 à risque.
    assert ("117 risques de hausse sur l'ensemble des marchés. "
            "Suivez des marchés depuis leur fiche pour en recevoir le détail.") in texte
    assert "prévu à" not in texte


def test_contenu_suit_le_bandeau(base_archives, tmp_path, monkeypatch):
    bd = base_archives
    admin, analyste = _admin(bd), _abonne(bd, "ana@ong.org")

    # « Données trop anciennes » : derniers prix (2026-10) à 8 mois de la cible : aucune ligne préparée.
    lointaine = Publication(statut="publiee", source="calcul", methode="modele", mois_origine="2027-03",
                            publiee_le=datetime.now(UTC))
    bd.add(lointaine)
    bd.flush()
    p = bd.execute(select(Prevision).limit(1)).scalar_one()
    bd.add(Prevision(publication_id=lointaine.id, market_id=p.market_id, cereale=p.cereale, horizon=3,
                     mois_cible="2027-06", dernier_prix=200.0, prevision=300.0, naive_corrigee=250.0,
                     naive=200.0, alerte=True))
    bd.commit()
    assert affichage._reunion(bd, notifications.mois_reunion_de(lointaine))[2].etat == "donnees_trop_anciennes"
    assert notifications.preparer(bd, lointaine) == 0
    bd.commit()
    assert _lignes_notification(bd) == []
    texte = notifications.contenu(bd, lointaine, analyste, "J")[1]
    assert confiance.MESSAGE_TROP_ANCIEN in texte and "risque" not in texte.lower()
    bd.delete(lointaine)
    bd.commit()

    # Mode référence : grandeur de référence (naïve corrigée) et seuil de la calibration de référence.
    brouillon = brouillon_synthetique(bd, tmp_path)  # modèle : 9999 partout, toutes les lignes en risque
    for q in bd.execute(select(Prevision).where(Prevision.publication_id == brouillon.id)).scalars():
        q.naive_corrigee = q.dernier_prix * (1.5 if (q.market_id, q.cereale) == (_id(bd, "Boromo"), "mil") else 1.0)
    bd.commit()
    pub = _publier(bd, brouillon, admin)
    _suivre(bd, analyste, "Boromo", "Kaya")
    seuil, methode = confiance.regle_affichage("reference", 3)
    assert seuil == 3.5  # calibration versionnée de la référence (h3 : 0,035), distincte du modèle (5,5)
    reference = EtatConfiance("reference", "reference", confiance.MESSAGE_REFERENCE, False, None, None, 3,
                              seuil_alerte_pct=seuil, methode_intervalle=methode)
    monkeypatch.setattr(confiance, "etat_reunion", lambda bd, h, avant=None: reference)

    texte = notifications.contenu(bd, pub, analyste, "J")[1]

    assert confiance.MESSAGE_REFERENCE in texte and confiance.MESSAGE_SUIVI_INSUFFISANT not in texte
    assert f"Risque de hausse{NBSP}: hausse prévue de plus de 3,5{NBSP}%." in texte
    assert ("\n".join([f"1 risque de hausse sur vos 2 marchés suivis{NBSP}:",
                       f"- Boromo (Boucle du Mouhoun), mil{NBSP}: +50,0{NBSP}% prévu à 3 mois"])
            + "\n\n" + INTERVALLE + "\n\n") in texte


# --- Envoi ---

def test_envoi_marque_envoyee_et_hache_le_jeton(base_archives, tmp_path, boite, caplog):
    bd = base_archives
    admin = _admin(bd)
    _abonne(bd, "ana@ong.org")
    pub = _publier(bd, brouillon_synthetique(bd, tmp_path), admin)
    (ligne,) = _lignes_notification(bd)
    assert (ligne.statut, ligne.hash_jeton, ligne.tentatives) == ("en_attente", None, 0)

    with caplog.at_level(logging.DEBUG):
        assert notifications.envoyer_en_attente(bd) == BilanEnvoi(envoyees=1)

    ((destinataire, sujet, texte),) = boite
    assert destinataire == "ana@ong.org" and sujet == SUJET
    jeton = _jeton(texte)
    # En-tête de désabonnement (RFC 2369) : même lien que dans le texte (sans désabonnement en un clic, RFC 8058).
    assert boite.entetes == [{"List-Unsubscribe": f"<{reglages().url_web}/desabonnement?jeton={jeton}>"}]
    (ligne,) = _lignes_notification(bd)
    assert ligne.statut == "envoyee" and ligne.envoyee_le is not None and ligne.erreur is None
    assert ligne.tentatives == 0 and ligne.publication_id == pub.id
    assert ligne.hash_jeton == hashlib.sha256(jeton.encode()).hexdigest()
    # Le jeton n'est nulle part en base, ni dans les journaux de l'application (ni le texte du courriel).
    with db.moteur().connect() as cx:
        for table in inspect(cx).get_table_names():
            n = cx.execute(text(f'SELECT count(*) FROM "{table}" t WHERE t::text LIKE :m'),
                           {"m": f"%{jeton}%"}).scalar()
            assert n == 0, table
    assert jeton not in caplog.text and "Bonjour" not in caplog.text
    assert notifications.envoyer_en_attente(bd) == BilanEnvoi() and len(boite) == 1  # rien à renvoyer


def test_envoi_en_panne_ne_touche_pas_la_publication(client, base_archives, tmp_path, monkeypatch):
    bd = base_archives
    _admin(bd)
    a, b = _abonne(bd, "a@ong.org"), _abonne(bd, "b@ong.org")
    pub = brouillon_synthetique(bd, tmp_path)
    appels = []
    en_panne = {"a@ong.org", "b@ong.org"}

    def envoyer(destinataire, sujet, texte, entetes=None):
        appels.append(destinataire)
        if destinataire in en_panne:
            raise ConnectionRefusedError("SMTP indisponible")

    monkeypatch.setattr(courriel, "envoyer", envoyer)
    assert connecter(client, "admin@sp.org").status_code == 200

    r = client.post(URL_PUBLIER.format(pub.id), json={"acquittement": False})

    assert r.status_code == 200 and r.json()["statut"] == "publiee"  # aucune exception ne remonte
    bd.expire_all()
    assert bd.get(Publication, pub.id).statut == "publiee"
    lignes = _lignes_notification(bd)
    assert [(l.statut, l.tentatives, l.erreur, l.hash_jeton) for l in lignes] == [
        ("echec", 1, "ConnectionRefusedError", None)] * 2

    en_panne.discard("a@ong.org")  # relance : a passe, b échoue encore
    assert notifications.envoyer_en_attente(bd) == BilanEnvoi(envoyees=1, echecs=1)
    statuts = {l.compte_id: (l.statut, l.tentatives) for l in _lignes_notification(bd)}
    assert statuts == {a.id: ("envoyee", 1), b.id: ("echec", 2)}
    assert notifications.envoyer_en_attente(bd) == BilanEnvoi(echecs=1)
    assert notifications.envoyer_en_attente(bd) == BilanEnvoi()  # 3 tentatives : plus de relance
    statuts = {l.compte_id: (l.statut, l.tentatives) for l in _lignes_notification(bd)}
    assert statuts == {a.id: ("envoyee", 1), b.id: ("echec", 3)}
    assert appels.count("b@ong.org") == 3 and appels.count("a@ong.org") == 2
    bd.expire_all()
    assert bd.get(Publication, pub.id).statut == "publiee"


def test_tache_de_fond_n_echoue_jamais(monkeypatch, caplog):
    def panne(bd, limite=200):
        raise RuntimeError("base indisponible")

    monkeypatch.setattr(notifications, "envoyer_en_attente", panne)
    with caplog.at_level(logging.WARNING):
        notifications.envoyer_apres_publication()  # aucune exception
    assert "RuntimeError" in caplog.text and "base indisponible" not in caplog.text


def test_pas_de_doublon_en_envoi_concurrent(base_archives, tmp_path, monkeypatch):
    bd = base_archives
    admin = _admin(bd)
    adresses = [f"abonne{i}@ong.org" for i in range(6)]
    for adresse in adresses:
        _abonne(bd, adresse)
    _publier(bd, brouillon_synthetique(bd, tmp_path), admin)
    envois, verrou = [], threading.Lock()

    def envoyer(destinataire, sujet, texte, entetes=None):
        time.sleep(0.05)  # envoi lent : l'autre passage a le temps de chercher des lignes
        with verrou:
            envois.append(destinataire)

    monkeypatch.setattr(courriel, "envoyer", envoyer)
    barriere = threading.Barrier(2)
    bilans, erreurs = [], []

    def passage():
        try:
            with db.SessionLocal() as session:
                barriere.wait()
                bilans.append(notifications.envoyer_en_attente(session))
        except Exception as e:  # noqa: BLE001
            erreurs.append(e)

    fils = [threading.Thread(target=passage) for _ in range(2)]
    for f in fils:
        f.start()
    for f in fils:
        f.join(timeout=60)

    assert erreurs == [] and len(bilans) == 2
    assert sorted(envois) == sorted(adresses)  # un et un seul courriel par ligne
    assert sum(b.envoyees for b in bilans) == 6 and sum(b.echecs + b.ignorees for b in bilans) == 0
    assert {l.statut for l in _lignes_notification(bd)} == {"envoyee"}


def test_compte_desactive_avant_envoi(base_archives, tmp_path, boite):
    bd = base_archives
    admin = _admin(bd)
    desactive, desabonne = _abonne(bd, "d@ong.org"), _abonne(bd, "e@ong.org")
    supprime, garde = _abonne(bd, "s@ong.org"), _abonne(bd, "g@ong.org")
    _publier(bd, brouillon_synthetique(bd, tmp_path), admin)
    assert len(_lignes_notification(bd)) == 4
    gestion_comptes.desactiver(bd, desactive)
    desabonne.notifications_publication = False
    bd.commit()
    supprime_id = supprime.id
    bd.execute(text("DELETE FROM comptes WHERE id = :i"), {"i": supprime_id})
    bd.commit()

    assert notifications.envoyer_en_attente(bd) == BilanEnvoi(envoyees=1, ignorees=2)

    assert [d for d, _, _ in boite] == ["g@ong.org"]
    lignes = {l.compte_id: (l.statut, l.erreur, l.hash_jeton) for l in _lignes_notification(bd)}
    assert lignes[desactive.id] == lignes[desabonne.id] == ("ignoree", notifications.MSG_COMPTE, None)
    assert supprime_id not in lignes and lignes[garde.id][0] == "envoyee"


def _publication_synthetique(bd, origine, dernier):
    """Un marché, ses prix de ``dernier`` (chargés avant la publication) et une publication « modele »
    d'origine ``origine`` visant origine + 3 à h = 3 (réunion servie : origine + 2) ; mil en risque (+20 %)."""
    publiee_le = datetime(2027, 6, 1, tzinfo=UTC)
    if bd.get(Marche, 1) is None:
        bd.add(Marche(market_id=1, nom="Kaya", region="Centre-Nord", latitude=13.0, longitude=-1.0))
    for c in ("mil", "sorgho", "mais"):
        bd.merge(Prix(market_id=1, cereale=c, mois=dernier, prix_brut=200.0, prix=200.0,
                      charge_le=publiee_le - timedelta(days=1)))
    publication = Publication(statut="publiee", source="calcul", methode="modele", mois_origine=origine,
                              publiee_le=publiee_le)
    bd.add(publication)
    bd.flush()
    cible = affichage.mois_depuis_indice(affichage.indice_mois(origine) + 3)
    for c, prevision in (("mil", 240.0), ("sorgho", 200.0), ("mais", 200.0)):
        bd.add(Prevision(publication_id=publication.id, market_id=1, cereale=c, horizon=3, mois_cible=cible,
                         dernier_prix=200.0, prevision=prevision, borne_basse=prevision, borne_haute=prevision,
                         naive_corrigee=200.0, naive=200.0, alerte=prevision > 200.0))
    bd.commit()
    return publication


def test_de_mois_elision():
    assert [de_mois(f"2027-{m:02d}") for m in (1, 4, 8, 10, 12)] == [
        "de janvier 2027", "d'avril 2027", "d'août 2027", "d'octobre 2027", "de décembre 2027"]


@pytest.mark.parametrize("origine, sujet, presentation", [
    ("2027-02", f"SahelPredict{NBSP}: prévisions publiées pour la réunion d'avril 2027",
     "Les prévisions de SahelPredict pour la réunion d'avril 2027 sont publiées.\n"
     "Prévisions à 3 mois, à partir des prix de février 2027 (dernier mois publié)."),
    ("2026-10", f"SahelPredict{NBSP}: prévisions publiées pour la réunion de décembre 2026",
     "Les prévisions de SahelPredict pour la réunion de décembre 2026 sont publiées.\n"
     "Prévisions à 3 mois, à partir des prix d'octobre 2026 (dernier mois publié)."),
])
def test_contenu_elision_des_mois(bd, origine, sujet, presentation):
    publication = _publication_synthetique(bd, origine, dernier=origine)
    analyste = _abonne(bd, "ana@ong.org")
    s, texte = notifications.contenu(bd, publication, analyste, "J")
    assert s == sujet
    assert presentation in texte
    assert " de a" not in texte and " de o" not in texte


def test_relance_apres_une_publication_plus_recente(bd, boite):
    """« À partir des prix de {mois} » : origine de la publication du courriel (comme l'accueil), pas le
    dernier mois chargé depuis, même si une publication plus récente a été faite avant la relance."""
    publication = _publication_synthetique(bd, "2027-02", dernier="2027-02")
    _abonne(bd, "ana@ong.org")
    assert notifications.preparer(bd, publication) == 1
    bd.commit()
    _publication_synthetique(bd, "2027-03", dernier="2027-03")  # prix de mars chargés, réunion de mai
    assert affichage.dernier_mois_publie(bd) == "2027-03"
    assert affichage.publication_de_reunion(bd, "2027-04").id == publication.id  # avril : toujours servie

    assert notifications.envoyer_en_attente(bd) == BilanEnvoi(envoyees=1)

    ((_, sujet, texte),) = boite
    assert sujet == f"SahelPredict{NBSP}: prévisions publiées pour la réunion d'avril 2027"
    assert "Prévisions à 3 mois, à partir des prix de février 2027 (dernier mois publié)." in texte
    assert "mars 2027" not in texte


def test_envoi_donnees_trop_anciennes(bd, boite):
    """Les derniers prix publiés reculent entre la publication et l'envoi (h ≥ 5) : ligne ignorée."""
    publication = _publication_synthetique(bd, "2027-02", dernier="2027-02")
    analyste = _abonne(bd, "ana@ong.org")
    assert notifications.preparer(bd, publication) == 1
    bd.commit()
    bd.execute(text("DELETE FROM prix WHERE mois = '2027-02'"))
    bd.commit()
    _publication_synthetique(bd, "2026-08", dernier="2026-10")  # derniers prix : 2026-10, h = 7 pour avril
    assert affichage._reunion(bd, "2027-04")[0] is None
    assert affichage.publication_de_reunion(bd, "2027-04").id == publication.id

    assert notifications.envoyer_en_attente(bd) == BilanEnvoi(ignorees=1)

    (ligne,) = _lignes_notification(bd, publication.id)
    assert (ligne.compte_id, ligne.statut, ligne.erreur) == (analyste.id, "ignoree", notifications.MSG_TROP_ANCIEN)
    assert boite == []


def test_publication_remplacee_avant_envoi(base_archives, tmp_path, boite):
    bd = base_archives
    admin = _admin(bd)
    _abonne(bd, "ana@ong.org")
    pub = _publier(bd, brouillon_synthetique(bd, tmp_path), admin)
    # Une autre publication sert désormais la même réunion (cible 2027-02), publiée plus tard.
    autre = Publication(statut="publiee", source="calcul", methode="modele", mois_origine="2026-11",
                        publiee_le=pub.publiee_le + timedelta(hours=1))
    bd.add(autre)
    bd.flush()
    p = bd.execute(select(Prevision).where(Prevision.publication_id == pub.id, Prevision.horizon == 3)
                   .limit(1)).scalar_one()
    bd.add(Prevision(publication_id=autre.id, market_id=p.market_id, cereale=p.cereale, horizon=3,
                     mois_cible="2027-02", dernier_prix=p.dernier_prix, prevision=p.prevision,
                     naive_corrigee=p.naive_corrigee, naive=p.naive, alerte=False))
    bd.commit()
    assert affichage.publication_de_reunion(bd, "2027-01").id == autre.id

    assert notifications.envoyer_en_attente(bd) == BilanEnvoi(ignorees=1)

    (ligne,) = _lignes_notification(bd)
    assert (ligne.statut, ligne.erreur) == ("ignoree", "Publication remplacée avant l'envoi.")
    assert boite == []


def test_tache_envoyer_notifications(base_archives, tmp_path, boite, capsys):
    bd = base_archives
    admin = _admin(bd)
    _abonne(bd, "ana@ong.org")
    _publier(bd, brouillon_synthetique(bd, tmp_path), admin)
    assert envoyer_notifications.main() == 0
    assert capsys.readouterr().out == (
        f"Courriels de publication{NBSP}: 1 envoyé(s), 0 en échec, 0 ignoré(s).\n")
    assert len(boite) == 1


# --- Configuration de l'envoi (adresse web publique exigée dès que le serveur SMTP n'est pas local) ---

def test_url_web_sans_barre_finale(base_archives, tmp_path, boite, regler):
    regler(url_web="https://sahelpredict.example/")
    assert reglages().url_web == "https://sahelpredict.example"
    bd = base_archives
    admin = _admin(bd)
    _abonne(bd, "ana@ong.org")
    _publier(bd, brouillon_synthetique(bd, tmp_path), admin)
    notifications.envoyer_en_attente(bd)
    ((_, _, texte),) = boite
    assert "https://sahelpredict.example/?reunion=2027-01" in texte
    assert "https://sahelpredict.example/desabonnement?jeton=" in texte and "example//" not in texte


@pytest.mark.parametrize("smtp, url_web, origine", [
    ("smtp.example.org", "http://localhost:3000", "https://sahelpredict.example"),
    ("smtp.example.org", "https://sahelpredict.example", "http://127.0.0.1:3000"),
    ("10.0.0.5", "http://127.0.0.1:3000/", "http://localhost:3000"),
])
def test_envoi_refuse_smtp_distant_et_adresse_web_locale(base_archives, tmp_path, boite, regler, caplog, capsys,
                                                         smtp, url_web, origine):
    """Un serveur SMTP réel avec une adresse web locale enverrait des liens inutilisables à de vrais abonnés :
    rien n'est envoyé, les lignes restent en attente (aucune tentative comptée), l'erreur est journalisée par
    son type et le bilan le dit."""
    bd = base_archives
    admin = _admin(bd)
    _abonne(bd, "ana@ong.org")
    _publier(bd, brouillon_synthetique(bd, tmp_path), admin)
    regler(smtp_hote=smtp, url_web=url_web, origine_web=origine)

    with caplog.at_level(logging.WARNING):
        bilan = notifications.envoyer_en_attente(bd)

    assert bilan == BilanEnvoi(refus="AdresseWebLocale")
    assert boite == []
    (ligne,) = _lignes_notification(bd)
    assert (ligne.statut, ligne.tentatives, ligne.erreur, ligne.hash_jeton) == ("en_attente", 0, None, None)
    assert "AdresseWebLocale" in caplog.text
    assert envoyer_notifications.main() == 2  # mise en ligne : refus du garde-fou, code 2 (tâche planifiée)
    assert capsys.readouterr().out == (
        f"Courriels de publication{NBSP}: envoi refusé (AdresseWebLocale){NBSP}: serveur SMTP non local et "
        "adresse web locale (SAHELPREDICT_URL_WEB ou SAHELPREDICT_ORIGINE_WEB). "
        "Les courriels restent en attente.\n")


@pytest.mark.parametrize("smtp, url_web, origine", [
    ("mailpit", "http://localhost:3000", "http://localhost:3000"),
    ("localhost", "http://127.0.0.1:3000", "http://127.0.0.1:3000"),
    ("127.0.0.1", "http://localhost:3000", "http://localhost:3000"),
    ("smtp.example.org", "https://sahelpredict.example", "https://sahelpredict.example"),
])
def test_envoi_admis(base_archives, tmp_path, boite, regler, smtp, url_web, origine):
    bd = base_archives
    admin = _admin(bd)
    _abonne(bd, "ana@ong.org")
    _publier(bd, brouillon_synthetique(bd, tmp_path), admin)
    regler(smtp_hote=smtp, url_web=url_web, origine_web=origine)
    assert notifications.envoyer_en_attente(bd) == BilanEnvoi(envoyees=1) and len(boite) == 1


def test_courriel_porte_les_entetes_supplementaires(monkeypatch):
    """``courriel.envoyer`` ajoute les en-têtes demandés (ici List-Unsubscribe) au message SMTP."""
    messages = []

    class SMTPFactice:
        def __init__(self, hote, port, timeout):
            pass

        def __enter__(self):
            return self

        def __exit__(self, *exc):
            return False

        def send_message(self, message):
            messages.append(message)

    monkeypatch.setattr(courriel.smtplib, "SMTP", SMTPFactice)
    courriel.envoyer("ana@ong.org", "Sujet", "Texte",
                     entetes={"List-Unsubscribe": "<https://sahelpredict.example/desabonnement?jeton=J>"})
    courriel.envoyer("ana@ong.org", "Sujet", "Texte")
    assert messages[0]["List-Unsubscribe"] == "<https://sahelpredict.example/desabonnement?jeton=J>"
    assert messages[1]["List-Unsubscribe"] is None


# --- Désabonnement ---

@pytest.fixture
def jeton_envoye(base_archives, tmp_path, boite):
    bd = base_archives
    admin = _admin(bd)
    ana = _abonne(bd, "ana@ong.org")
    _publier(bd, brouillon_synthetique(bd, tmp_path), admin)
    notifications.envoyer_en_attente(bd)
    return ana, _jeton(boite[0][2])


def _preference(bd, compte):
    bd.expire_all()
    return bd.get(Compte, compte.id).notifications_publication


def test_desabonnement(client, base_archives, jeton_envoye, ip_client):
    bd = base_archives
    ana, jeton = jeton_envoye
    # Origine non admise : refusé avant tout traitement (et avant la limitation des tentatives).
    r = client.post(URL_DESABONNEMENT, json={"jeton": jeton}, headers={"Origin": "https://ailleurs.example"})
    assert r.status_code == 403 and r.json()["detail"] == "Origine refusée"
    assert _preference(bd, ana) is True
    # Sans session : le jeton suffit ; idempotent. La date du consentement est effacée avec la préférence.
    bd.execute(text("UPDATE comptes SET notifications_activees_le = now() WHERE id = :i"), {"i": ana.id})
    bd.commit()
    for _ in range(2):
        r = client.post(URL_DESABONNEMENT, json={"jeton": jeton})
        assert r.status_code == 200 and r.json() == {"message": MSG_DESABONNEMENT}
        assert _preference(bd, ana) is False
        assert bd.get(Compte, ana.id).notifications_activees_le is None
    r = client.post(URL_DESABONNEMENT, json={"jeton": "inconnu"})
    assert r.status_code == 404 and r.json()["detail"] == "Lien invalide ou expiré."
    assert client.post(URL_DESABONNEMENT, json={"jeton": ""}).status_code == 422
    # Limitation comme les autres routes publiques : 5 tentatives par adresse IP et par heure.
    ip_client["ip"] = "10.0.0.9"
    for _ in range(5):
        assert client.post(URL_DESABONNEMENT, json={"jeton": "inconnu"}).status_code == 404
    r = client.post(URL_DESABONNEMENT, json={"jeton": jeton})
    assert r.status_code == 429 and r.json()["detail"] == "Trop de tentatives, réessayez dans 15 minutes."
    assert {t.type for t in bd.execute(select(Tentative)).scalars()} == {"desabonnement"}
    # Rien du jeton n'est journalisé.
    assert all(jeton not in str(e.details) for e in bd.execute(select(EntreeJournal)).scalars())


def test_desabonnement_exige_post(client, base_archives, jeton_envoye):
    ana, jeton = jeton_envoye
    for url in (URL_DESABONNEMENT, f"{URL_DESABONNEMENT}?jeton={jeton}"):
        assert client.get(url).status_code == 405
    assert _preference(base_archives, ana) is True  # une ouverture automatique du lien ne change rien


# --- Purge, vue d'ensemble de l'administration ---

def test_purge_notifications_12_mois(bd):
    publication = semer_suivi(bd)
    a, b = creer_compte_actif(bd, "a@ong.org"), creer_compte_actif(bd, "b@ong.org")
    maintenant = datetime.now(UTC)
    bd.add_all([
        Notification(publication_id=publication.id, compte_id=a.id, statut="envoyee",
                     cree_le=maintenant - timedelta(days=400)),
        Notification(publication_id=publication.id, compte_id=b.id, statut="envoyee",
                     cree_le=maintenant - timedelta(days=30)),
    ])
    bd.commit()
    r = purger.purger(bd, maintenant)
    assert r["notifications"] == 1 and r["comptes_en_erreur"] == 0
    assert [n.compte_id for n in _lignes_notification(bd)] == [b.id]


def test_purge_continue_apres_une_erreur_de_suppression(bd, monkeypatch):
    """Reliquat (a) du lot 2 : un compte refusé supprimé entre-temps par un administrateur
    (``CompteInconnu``) n'interrompt pas la purge."""
    maintenant = datetime.now(UTC)
    refuses = []
    for adresse in ("premier@ong.org", "second@ong.org"):
        c = creer_compte_actif(bd, adresse, statut="refuse")
        c.refuse_le = maintenant - timedelta(days=40)
        refuses.append(c)
    bd.add(Tentative(type="connexion", ip="10.0.0.1", courriel="x@y.z", le=maintenant - timedelta(days=400)))
    bd.commit()
    vraie, premier = gestion_comptes.supprimer, refuses[0].id

    def supprimer(session, compte, **kwargs):
        if compte.id == premier:  # un administrateur le supprime juste avant
            with db.moteur().begin() as cx:
                cx.execute(text("DELETE FROM comptes WHERE id = :i"), {"i": compte.id})
        return vraie(session, compte, **kwargs)

    monkeypatch.setattr(purger.gestion_comptes, "supprimer", supprimer)
    r = purger.purger(bd, maintenant)
    assert (r["comptes_refuses"], r["comptes_en_erreur"], r["tentatives"]) == (1, 1, 1)
    bd.expire_all()
    assert bd.execute(select(Compte)).scalars().all() == []


def test_apercu_compte_les_notifications(client, base_archives, tmp_path):
    bd = base_archives
    admin = _admin(bd)
    assert connecter(client, "admin@sp.org").status_code == 200
    libelles = {"envoyees": "Envoyés", "en_attente": "En attente", "echec": "En échec", "ignorees": "Ignorés"}
    vide = {"envoyees": 0, "en_attente": 0, "echec": 0, "ignorees": 0, "relancables": 0, "libelles": libelles}
    assert client.get("/api/v1/admin/apercu").json()["notifications_derniere_publication"] == vide
    archive = bd.execute(select(Publication).where(Publication.source == "archive")).scalars().first()
    comptes = [_abonne(bd, f"c{i}@ong.org") for i in range(7)]
    bd.add(Notification(publication_id=archive.id, compte_id=comptes[0].id, statut="echec"))  # autre publication
    bd.commit()
    pub = _publier(bd, brouillon_synthetique(bd, tmp_path), admin)
    lignes = _lignes_notification(bd, pub.id)
    assert len(lignes) == 7
    reglages_lignes = (("envoyee", 0), ("envoyee", 1), ("en_attente", 0), ("echec", 1), ("echec", 2),
                       ("echec", notifications.TENTATIVES_MAX), ("ignoree", 0))
    for ligne, (statut, tentatives) in zip(lignes, reglages_lignes):
        ligne.statut, ligne.tentatives = statut, tentatives
    bd.commit()
    a = client.get("/api/v1/admin/apercu").json()
    assert a["derniere_publication"]["id"] == pub.id
    # Relançables : en attente, ou en échec à moins de 3 tentatives (l'échec à 3 tentatives est définitif).
    assert a["notifications_derniere_publication"] == {
        "envoyees": 2, "en_attente": 1, "echec": 3, "ignorees": 1, "relancables": 3, "libelles": libelles}
    for ligne in lignes:
        if ligne.statut != "echec" or ligne.tentatives < notifications.TENTATIVES_MAX:
            ligne.statut = "envoyee"
    bd.commit()
    decompte = client.get("/api/v1/admin/apercu").json()["notifications_derniere_publication"]
    assert (decompte["echec"], decompte["relancables"]) == (1, 0)  # seuls restent des échecs définitifs


def test_apercu_sans_publication(client, bd):
    _admin(bd)
    assert connecter(client, "admin@sp.org").status_code == 200
    assert client.get("/api/v1/admin/apercu").json()["notifications_derniere_publication"] is None


# --- Reliquat (c) du lot 2 : fins de ligne du motif de refus ---

def test_motif_de_refus_normalise(bd, boite):
    assert controler_motif_refus(" Ligne 1\r\nLigne 2\rLigne 3\n ") == "Ligne 1\nLigne 2\nLigne 3"
    cible = creer_compte_actif(bd, "ana@ong.org", statut="en_attente")
    compte = gestion_comptes.refuser(bd, cible, "Organisation inconnue.\r\nJoindre une lettre.\rMerci.")
    assert compte.motif_refus == "Organisation inconnue.\nJoindre une lettre.\nMerci."
    ((_, _, texte),) = boite
    assert "\r" not in texte and f"Motif{NBSP}: Organisation inconnue.\nJoindre une lettre.\nMerci." in texte


def test_migration_0006_montee_et_descente(monkeypatch):
    """0005 -> 0006 admet le type « desabonnement » ; la descente supprime ces tentatives et le refuse à nouveau."""
    from alembic import command
    from alembic.config import Config
    from sqlalchemy import create_engine
    from sqlalchemy.engine import make_url
    from sqlalchemy.exc import IntegrityError

    from sahelapi import config
    from tests.conftest import RACINE_API, URL_TEST, base_de_test_valide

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
    inserer = text("INSERT INTO tentatives (type, ip, reussie) VALUES (:t, '10.0.0.1', false)")
    try:
        cfg = Config(str(RACINE_API / "alembic.ini"))
        cfg.set_main_option("script_location", str(RACINE_API / "migrations"))
        command.upgrade(cfg, "0006")
        with moteur.begin() as cx:
            cx.execute(inserer, {"t": "desabonnement"})
            cx.execute(inserer, {"t": "connexion"})
        command.downgrade(cfg, "0005")
        with moteur.begin() as cx:
            assert cx.execute(text("SELECT type FROM tentatives")).scalars().all() == ["connexion"]
        with pytest.raises(IntegrityError, match="ck_tentatives_type"):
            with moteur.begin() as cx:
                cx.execute(inserer, {"t": "desabonnement"})
        command.upgrade(cfg, "0006")
        with moteur.begin() as cx:
            cx.execute(inserer, {"t": "desabonnement"})
            assert sorted(cx.execute(text("SELECT type FROM tentatives")).scalars()) == ["connexion", "desabonnement"]
    finally:
        moteur.dispose()
        config.reglages.cache_clear()
        with admin.connect() as cx:
            cx.execute(text(f'DROP DATABASE IF EXISTS "{nom}" WITH (FORCE)'))
        admin.dispose()
