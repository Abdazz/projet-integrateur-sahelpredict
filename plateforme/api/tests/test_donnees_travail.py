"""Tâche 4 du lot 2 : données de travail substituables, fusion des prix, bandeau gelé ligne à ligne."""
import os
import subprocess
import sys
from datetime import datetime, timezone

import pandas as pd

from sahelapi import confiance
from sahelapi.config import reglages
from sahelapi.modeles import Prix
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
    assert gele["mois_de_suivi"] == 3 and gele["erreur_modele_3m"] is not None

    x = bd.query(Prix).filter_by(mois="2026-12").filter(Prix.prix.is_not(None)).first()
    df = pd.DataFrame([{"market_id": x.market_id, "cereale": x.cereale, "mois": "2026-12",
                        "prix_brut": x.prix + 50.0, "prix": x.prix + 50.0,
                        "fige": False, "suspect": False, "interpole": False}])
    fusion = charger_donnees.fusionner_prix(bd, df, datetime(2027, 3, 20, tzinfo=UTC))
    bd.commit()
    assert [(r.market_id, r.cereale, r.mois) for r in fusion.revises] == [(x.market_id, x.cereale, "2026-12")]

    apres = client_connecte.get("/api/v1/reunions/2027-03").json()["etat"]
    # Gel ligne à ligne : la valeur révisée (+50) n'entre pas dans le bandeau de la réunion ; la ligne révisée
    # sort du calcul (sa valeur d'origine n'est pas conservée), d'où un écart infime sur l'erreur du modèle.
    assert {k: v for k, v in apres.items() if k != "erreur_modele_3m"} == \
        {k: v for k, v in gele.items() if k != "erreur_modele_3m"}
    assert abs(apres["erreur_modele_3m"] - gele["erreur_modele_3m"]) < 0.1
    assert confiance.etat_reunion(bd, 3, avant=pub.publiee_le).erreur_reference_3m == gele["erreur_reference_3m"]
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
