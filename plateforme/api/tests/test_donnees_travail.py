"""Tâche 4 du lot 2 : données de travail substituables, fusion des prix, bandeau gelé ligne à ligne."""
import os
import subprocess
import sys
from datetime import datetime, timedelta, timezone

import pandas as pd

from sahelapi import confiance
from sahelapi.config import reglages
from sahelapi.modeles import Prix, RevisionPrix
from taches import charger_donnees
from taches.charger_donnees import Revision
from tests.test_revue_finale import _publication_de_mars, _trois_mois_defavorables

UTC = timezone.utc


def lancer_python(code: str, env: dict[str, str]) -> str:
    """Exécute ``code`` dans un sous-processus (caches neufs), PYTHONPATH = src."""
    src = str(reglages().racine_depot / "src")
    base = {k: v for k, v in os.environ.items() if k != "SAHELPREDICT_PREPARE"}
    resultat = subprocess.run([sys.executable, "-c", code], env=base | env | {"PYTHONPATH": src},
                              check=True, capture_output=True, text=True)
    return resultat.stdout


def test_variable_prepare(tmp_path):
    court = tmp_path / "prepare.csv"
    df = pd.read_csv(reglages().racine_depot / "data/processed/prix_cereales_mensuels.csv", dtype={"mois": str})
    df[df.mois <= "2026-08"].to_csv(court, index=False)
    code = "import variables, predire; print(variables.PREPARE); print(predire.dernier_mois_publie())"
    sortie = lancer_python(code, env={"SAHELPREDICT_PREPARE": str(court)})
    assert sortie.splitlines() == [str(court), "2026-08"]
    defaut = lancer_python("import variables; print(variables.PREPARE)", env={})
    assert defaut.strip().endswith("data/processed/prix_cereales_mensuels.csv")


def _csv_prepare() -> pd.DataFrame:
    return pd.read_csv(reglages().racine_depot / "data/processed/prix_cereales_mensuels.csv")


def test_fusionner_prix(bd):
    charger_donnees.charger(bd)
    avant = {(p.market_id, p.cereale, p.mois): (p.prix, p.charge_le) for p in bd.query(Prix)}
    df = _csv_prepare()
    modele = df[(df.mois == "2026-10") & df.prix.notna()].iloc[0]
    nouvelle = modele.copy()
    nouvelle["mois"] = "2026-11"
    nouvelle["prix_brut"] = nouvelle["prix"] = 321.0
    df = pd.concat([df, nouvelle.to_frame().T], ignore_index=True)
    cle_rev = (int(modele.market_id), modele.cereale, "2026-10")
    ancien = avant[cle_rev][0]
    df.loc[(df.market_id == modele.market_id) & (df.cereale == modele.cereale) & (df.mois == "2026-10"),
           "prix"] = ancien + 12.0
    df["fige"], df["suspect"], df["interpole"] = df.fige.astype(bool), df.suspect.astype(bool), df.interpole.astype(bool)
    t = datetime(2027, 1, 20, tzinfo=UTC)

    fusion = charger_donnees.fusionner_prix(bd, df, t)
    bd.commit()

    assert fusion.nouveaux == 1
    assert fusion.revises == [Revision(cle_rev[0], cle_rev[1], "2026-10", ancien, ancien + 12.0)]
    assert fusion.inchanges == len(avant) - 1
    apres = {(p.market_id, p.cereale, p.mois): (p.prix, p.charge_le) for p in bd.query(Prix)}
    assert len(apres) == len(avant) + 1
    cle_nouv = (int(modele.market_id), modele.cereale, "2026-11")
    assert apres[cle_nouv] == (321.0, t)
    assert apres[cle_rev] == (ancien + 12.0, t)
    for cle, valeur in avant.items():
        if cle != cle_rev:
            assert apres[cle] == valeur


def test_prix_nul_puis_non_nul_est_nouveau(bd):
    charger_donnees.charger(bd)
    df = _csv_prepare()
    i = df.index[df.prix.notna()][0]
    cle = (int(df.loc[i, "market_id"]), df.loc[i, "cereale"], df.loc[i, "mois"])
    ancien = df.loc[i, "prix"]
    # Le prix devient nul : changement d'un prix non nul (révision), puis retour à une valeur : nouveau.
    nul = df.copy()
    nul.loc[i, "prix"] = float("nan")
    f1 = charger_donnees.fusionner_prix(bd, nul, datetime(2027, 1, 1, tzinfo=UTC))
    assert f1.revises == [Revision(*cle, ancien, None)] and f1.nouveaux == 0
    f2 = charger_donnees.fusionner_prix(bd, df, datetime(2027, 1, 2, tzinfo=UTC))
    assert f2.nouveaux == 1 and f2.revises == []


def test_revision_apres_publication_ne_change_pas_le_bandeau(client_connecte, base_archives):
    bd = base_archives
    _trois_mois_defavorables(bd)
    pub = _publication_de_mars(bd)
    gele = client_connecte.get("/api/v1/reunions/2027-03").json()["etat"]
    avantages_geles = confiance.avantages_mensuels(bd, avant=pub.publiee_le)
    assert gele["mois_de_suivi"] == 3 and gele["erreur_modele_3m"] is not None

    x = bd.query(Prix).filter_by(mois="2026-12").filter(Prix.prix.is_not(None)).first()
    df = pd.DataFrame([{"market_id": x.market_id, "cereale": x.cereale, "mois": "2026-12",
                        "prix_brut": x.prix + 50.0, "prix": x.prix + 50.0,
                        "fige": False, "suspect": False, "interpole": False}])
    fusion = charger_donnees.fusionner_prix(bd, df, datetime(2027, 3, 20, tzinfo=UTC))
    bd.commit()
    assert [(r.market_id, r.cereale, r.mois) for r in fusion.revises] == [(x.market_id, x.cereale, "2026-12")]

    assert client_connecte.get("/api/v1/reunions/2027-03").json()["etat"] == gele
    assert confiance.avantages_mensuels(bd, avant=pub.publiee_le) == avantages_geles
    assert bd.query(RevisionPrix).count() == 1
    # L'état d'aujourd'hui, lui, voit la valeur révisée.
    aujourdhui = confiance.etat_reunion(bd, 3)
    assert aujourdhui.erreur_reference_3m > gele["erreur_reference_3m"]


def test_lignes_suivies_et_publication_suivie(base_archives):
    bd = base_archives
    _trois_mois_defavorables(bd)
    mois, arrivee = confiance.arrivees_des_mois(bd)[0]
    pid = confiance.publication_suivie(bd, mois, arrivee, 3)
    assert pid is not None
    # Strict : une publication publiée à l'instant même de l'arrivée ne compte pas.
    assert confiance.publication_suivie(bd, mois, datetime(2020, 1, 1, tzinfo=UTC), 3) is None
    lignes = confiance.lignes_suivies(bd, pid, mois, 3)
    assert lignes and all(l.realise is not None and l.region for l in lignes)
    assert confiance.lignes_suivies(bd, pid, mois, 3, avant=arrivee) == []


def test_deux_revisions_successives_apres_la_publication(client_connecte, base_archives):
    bd = base_archives
    _trois_mois_defavorables(bd)
    pub = _publication_de_mars(bd)
    gele = client_connecte.get("/api/v1/reunions/2027-03").json()["etat"]
    avantages_geles = confiance.avantages_mensuels(bd, avant=pub.publiee_le)
    x = bd.query(Prix).filter_by(mois="2026-12").filter(Prix.prix.is_not(None)).first()
    cle = (x.market_id, x.cereale, "2026-12")
    origine = (x.prix, x.charge_le)
    for jour, delta in ((20, 50.0), (25, 30.0)):
        df = pd.DataFrame([{"market_id": cle[0], "cereale": cle[1], "mois": cle[2],
                            "prix_brut": x.prix + delta, "prix": x.prix + delta,
                            "fige": False, "suspect": False, "interpole": False}])
        fusion = charger_donnees.fusionner_prix(bd, df, datetime(2027, 3, jour, tzinfo=UTC))
        bd.commit()
        assert len(fusion.revises) == 1
    assert bd.query(RevisionPrix).count() == 2
    assert client_connecte.get("/api/v1/reunions/2027-03").json()["etat"] == gele
    assert confiance.avantages_mensuels(bd, avant=pub.publiee_le) == avantages_geles
    assert confiance.prix_connus(bd, pub.publiee_le, "2026-12")[cle] == origine
    # Entre les deux révisions, la valeur d'alors est celle de la première.
    entre = confiance.prix_connus(bd, datetime(2027, 3, 22, tzinfo=UTC), "2026-12")[cle]
    assert entre[0] == origine[0] + 50.0
    assert confiance.prix_connus(bd, None, "2026-12")[cle][0] == origine[0] + 30.0


def test_prix_connus_revision_vers_un_prix_nul(base_archives):
    """Un prix révisé vers « nul » : connu (valeur d'avant) jusqu'à la révision, absent ensuite."""
    bd = base_archives
    x = bd.query(Prix).filter_by(mois="2026-10").filter(Prix.prix.is_not(None)).first()
    cle = (x.market_id, x.cereale, "2026-11")
    t0, t1 = datetime(2026, 12, 15, tzinfo=UTC), datetime(2027, 1, 10, tzinfo=UTC)

    def ligne(prix):
        return pd.DataFrame([{"market_id": cle[0], "cereale": cle[1], "mois": cle[2], "prix_brut": prix,
                              "prix": prix, "fige": False, "suspect": False, "interpole": False}])

    assert charger_donnees.fusionner_prix(bd, ligne(250.0), t0).nouveaux == 1
    bd.commit()
    fusion = charger_donnees.fusionner_prix(bd, ligne(float("nan")), t1)
    bd.commit()
    assert [(r.ancien, r.nouveau) for r in fusion.revises] == [(250.0, None)]
    (rev,) = bd.query(RevisionPrix).all()
    assert (rev.ancien_prix, rev.nouveau_prix, rev.ancien_charge_le) == (250.0, None, t0)

    assert cle not in confiance.prix_connus(bd, None, "2026-11")           # valeur courante nulle
    assert cle not in confiance.prix_connus(bd, t0, "2026-11")             # pas encore chargé (strict)
    avant_revision = datetime(2027, 1, 9, tzinfo=UTC)
    assert confiance.prix_connus(bd, avant_revision, "2026-11")[cle] == (250.0, t0)
    # Strict : à l'instant même de la révision, elle n'est pas encore connue ; juste après, plus de prix.
    assert confiance.prix_connus(bd, t1, "2026-11")[cle] == (250.0, t0)
    assert cle not in confiance.prix_connus(bd, t1 + timedelta(microseconds=1), "2026-11")
    assert cle not in confiance.prix_connus(bd, datetime(2027, 2, 1, tzinfo=UTC), "2026-11")
