"""Jalon J7 : entraîne les modèles livrés (h = 3 et h = 4) et écrit leur fiche.

Modèle livré (choisi au J6 par la règle de décision, en validation seulement) :
    prévision = (Gradient Boosting résiduel avec les prix des marchés voisins + naïve corrigée de la saisonnalité) / 2
Le Gradient Boosting apprend log(p(o + h) / p(o)) moins la correction saisonnière ; la naïve corrigée multiplie
le dernier prix publié par le rapport des indices saisonniers (mois cible / mois d'origine).

Apprentissage : toutes les cibles jusqu'à FIN_APPRENTISSAGE (septembre 2026, fin du test). Les cibles publiées
ensuite (lot final) ne sont pas utilisées : elles serviront, une seule fois, à évaluer ce modèle livré dans le
rapport final. Seuil d'alerte et intervalle à 80 % : fixés en validation au J6.

Usage (depuis la racine du dépôt) : python src/entrainer.py   (moins d'une minute)
Sorties : modeles/modele_h3.joblib, modeles/modele_h4.joblib, modeles/fiche_modele.json
"""
import hashlib
import json
import platform
import subprocess
import sys
from datetime import date
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
import sklearn

sys.path.insert(0, str(Path(__file__).resolve().parent))
import amelioration as A  # noqa: E402
import evaluation as E5  # noqa: E402
import variables as V  # noqa: E402
import variables_j6 as W  # noqa: E402

MODELES = V.RACINE / "modeles"
FIN_APPRENTISSAGE = "2026-09"
NOM_MODELE = "boosting"
JEU = "J4 + voisins"
VARIABLES = A.JEUX[JEU]
VERSION = "1.0"


def empreinte(chemin):
    """Empreinte SHA-256 complète d'un fichier (change dès qu'un octet change)."""
    h = hashlib.sha256()
    with open(chemin, "rb") as f:
        for bloc in iter(lambda: f.read(1 << 20), b""):
            h.update(bloc)
    return h.hexdigest()


def commit():
    try:
        return subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=V.RACINE, capture_output=True,
                              text=True, check=True).stdout.strip()
    except (OSError, subprocess.CalledProcessError):
        return "inconnu"


def entrainer(df, h, fin=FIN_APPRENTISSAGE):
    """Pipeline résiduel appris sur les cibles <= fin, et indices saisonniers appris sur les mois <= fin."""
    X = W.construire(df, h, pluie=False)
    app = X[X["mois_cible"] <= fin]
    Xs = V.ajouter_saison(app, df, fin)
    pipe = A.pipeline(NOM_MODELE, VARIABLES).fit(Xs, Xs["y"] - Xs["ref_saison"])
    return pipe, V.indices_saisonniers(df, fin), len(app)


def main():
    MODELES.mkdir(exist_ok=True)
    df = V.charger()
    R6 = json.loads((V.RACINE / "reports" / "amelioration" / "resultats_j6.json").read_text(encoding="utf-8"))
    T6 = json.loads((V.RACINE / "reports" / "amelioration" / "resultats_test_j6.json").read_text(encoding="utf-8"))
    assert R6["choix"]["retenu"] == f"combinaison | {NOM_MODELE} | {JEU}" and R6["choix"]["bat_la_reference"]

    # Seuils d'alerte fixés en validation (même règle qu'au J5 : plus grand seuil gardant un rappel >= 50 %)
    v4 = pd.read_csv(V.RACINE / "reports" / "amelioration" / "predictions_validation_j6_h4.csv", dtype={"mois_cible": str})
    seuils = {3: T6["seuil_alerte_validation"], 4: E5.choisir_seuil(v4["prevision"] / v4["p0"] - 1, E5.evenement(v4))[0]}
    quantiles = {3: R6["intervalle_80_validation"], 4: R6["h4"]["intervalle_80_validation"]}

    lignes = {}
    for h in (3, 4):
        pipe, S, n = entrainer(df, h)
        lignes[h] = n
        joblib.dump({"h": h, "pipeline": pipe, "indices_saisonniers": S, "variables": VARIABLES,
                     "quantiles_erreur_log_80": quantiles[h], "seuil_alerte": seuils[h],
                     "fin_apprentissage": FIN_APPRENTISSAGE, "version": VERSION}, MODELES / f"modele_h{h}.joblib")

    infos = df.groupby("market_id")[["marche", "region"]].first()
    t3, t4 = T6["test_h3"], T6["test_h4"]
    fiche = {
        "nom": "SahelPredict : prévision du prix de détail du mil, du sorgho et du maïs",
        "version": VERSION, "date_entrainement": str(date.today()), "commit": commit(),
        "modele": ("moyenne à poids égaux (fixés à l'avance) de HistGradientBoostingRegressor résiduel (scikit-learn, "
                   "300 itérations, taux 0,05, 15 feuilles, 40 cas par feuille, L2 = 1) et de la naïve corrigée de la saisonnalité"),
        "tache": "prix de détail (FCFA/kg) au mois o + h, o étant le dernier mois publié par le PAM ; h = 3 (cœur) ou 4",
        "utilisateurs_et_decision": ("analystes de la sécurité alimentaire (ONG, PAM, SONAGESS) : inscrire ou non un marché "
                                     "dans la programmation du mois suivant (vente à prix social, transferts monétaires)"),
        "variables": {"entrees": VARIABLES + ["cereale", "region", "correction saisonnière"],
                      "dictionnaire": {**V.DICTIONNAIRE,
                                       "ecart_voisins": "log(p(o) / moyenne des prix connus des 3 marchés les plus proches en o)",
                                       "var_voisins_3": "moyenne des variations log sur 3 mois des 3 marchés les plus proches"}},
        "donnees": {"source": "PAM (WFP), Burkina Faso - Food Prices, HDX, licence CC BY-IGO",
                    "fichier": "data/processed/prix_cereales_mensuels.csv",
                    "sha256": empreinte(V.PREPARE), "lignes": int(len(df)),
                    "periode": [df["mois"].min(), df["mois"].max()],
                    "marches": int(df["market_id"].nunique()), "regions": sorted(infos["region"].unique().tolist()),
                    "brut_sha256": (empreinte(V.RACINE / "data" / "raw" / "wfp_food_prices_bfa.csv")
                                    if (V.RACINE / "data" / "raw" / "wfp_food_prices_bfa.csv").exists() else None)},
        "apprentissage": {"cibles_jusqu_a": FIN_APPRENTISSAGE, "lignes_h3": lignes[3], "lignes_h4": lignes[4],
                          "lot_final": "cibles publiées après septembre 2026, jamais utilisées : réservées au rapport final"},
        "evaluation": {
            "validation_croisee": {"protocole": "7 plis annuels 2018-2019 à 2024-2025, embargo de h mois",
                                   "mae_h3": R6["choix"]["mae_moyenne"], "reference_h3": R6["choix"]["reference_mae_moyenne"],
                                   "plis_gagnes_h3": R6["choix"]["plis_gagnes"],
                                   "mae_h4": R6["h4"]["mae_moyenne"], "reference_h4": R6["h4"]["reference_mae_moyenne"],
                                   "plis_gagnes_h4": R6["h4"]["plis_gagnes"]},
            "test_oct2025_sept2026": {"statut": T6["statut_test"],
                                      "mae_h3": t3["metriques"]["prevision"]["MAE"], "ic95_mae_h3": t3["ic95_MAE"]["prevision"],
                                      "naive_corrigee_h3": t3["metriques"]["naive_corrigee_saison"]["MAE"],
                                      "naive_h3": t3["metriques"]["naive"]["MAE"],
                                      "gain_sur_naive_corrigee_h3": t3["gain_sur_naive_corrigee_saison"],
                                      "mae_h4": t4["metriques"]["prevision"]["MAE"],
                                      "naive_corrigee_h4": t4["metriques"]["naive_corrigee_saison"]["MAE"],
                                      "couverture_intervalle_80_h3": t3["intervalle_80"]["couverture"],
                                      "largeur_intervalle_80_h3": t3["intervalle_80"]["largeur_moyenne_FCFA"],
                                      "alertes_h3": t3["alertes"]["retenu_j6"]}},
        "alerte": {"definition": "hausse prévue entre le dernier prix publié et la prévision supérieure au seuil",
                   "evenement_vise": "hausse réelle de plus de 20 % à l'horizon h",
                   "seuils": {f"h{h}": seuils[h] for h in seuils}},
        "intervalle_80": {"methode": "quantiles 10 % et 90 % des erreurs log de validation, par céréale",
                          "quantiles": {f"h{h}": quantiles[h] for h in quantiles}},
        "limites": [
            "40 marchés seulement ; la région du Sahel n'est pas couverte (Dori écarté pour prix figés)",
            "pas de prévision si le dernier mois publié a plus de 4 mois de retard sur le mois cible (données trop anciennes)",
            "chocs (2022) et baisses de récolte précoces mal anticipés ; intervalle large (environ 80 FCFA/kg)",
            "rappel des alertes modeste sur le test (45 %, IC 95 % [32 ; 60]) : l'alerte aide à trier, elle ne remplace pas l'analyste",
            "critère technique initial du J2 (MAE au plus 0,85 fois la naïve) non atteint",
        ],
        "usage_prevu": "aide à la préparation de la réunion mensuelle de programmation ; diffusion réservée aux acteurs humanitaires",
        "versions": {"python": platform.python_version(), "scikit-learn": sklearn.__version__, "pandas": pd.__version__,
                     "numpy": np.__version__, "joblib": joblib.__version__},
    }
    fiche["fichiers_modeles_sha256"] = {f"modele_h{h}.joblib": empreinte(MODELES / f"modele_h{h}.joblib") for h in (3, 4)}
    (MODELES / "fiche_modele.json").write_text(json.dumps(fiche, ensure_ascii=False, indent=2, default=float), encoding="utf-8")
    print(f"Modèles h = 3 ({lignes[3]} lignes) et h = 4 ({lignes[4]} lignes) sauvegardés ; seuils {seuils}")
    print(f"Données : {fiche['donnees']['sha256'][:16]}… ({len(df)} lignes, {fiche['donnees']['periode']})")


if __name__ == "__main__":
    main()
