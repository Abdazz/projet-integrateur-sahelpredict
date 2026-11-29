# SahelPredict : prévision du prix des céréales au Burkina Faso

Projet intégrateur du Master 1 Intelligence Artificielle, Université Aube Nouvelle (U-AUBEN), Ouagadougou,
année 2025-2026. Enseignant : Dr NKUNA WA NKUNA Charles.

## Objectif

Aider l'analyste sécurité alimentaire (ONG, PAM, SONAGESS) à décider, chaque début de mois M, quels marchés
inscrire dans la programmation du mois M+1 (vente à prix social, renforcement des transferts monétaires).
Le système prévoit le prix de détail du mil, du sorgho blanc et du maïs blanc sur 40 marchés, à 3 mois du
dernier mois publié (et à 4 mois en cas de retard de publication), avec un intervalle de prédiction à 80 %,
et signale les hausses prévues de plus de 20 %.

Documents de cadrage : `docs/` (fiche de cadrage J1, plan de projet J2).

## Équipe

| Membre | Rôle principal | Suppléance |
|---|---|---|
| Abdoul Aziz ZOROM | Chef de projet, responsable intégration (dépôt, tableau de bord) | Hassane MAHAMAT |
| Salifou KINDO | Responsable données, référent qualité et éthique | Abdoul Aziz ZOROM |
| Hassane MAHAMAT | Responsable modélisation | Salifou KINDO |

## Données

PAM, « Burkina Faso - Food Prices », sur HDX, licence CC BY-IGO. Voir `data/raw/README.md`.

## Structure

```
data/raw/          données brutes, jamais modifiées (non versionnées, voir le script de téléchargement)
data/processed/    données préparées, régénérées par les scripts de src/
notebooks/         01_exploration (J3), 02_modelisation (J4), 03_evaluation (J5)
src/               code réutilisable (.py)
reports/           rapports des jalons, figures, journaux de nettoyage et d'expériences, résultats
docs/              fiche de cadrage, plan de projet, comptes rendus, journal de bord
```

## Installation et reproduction

```
python -m venv .venv
source .venv/bin/activate          # Windows : .venv\Scripts\activate
pip install -r requirements.txt
python src/telecharger_donnees.py
python src/nettoyage.py            # data/raw -> data/processed + reports/journal_nettoyage.csv (J3)
jupyter nbconvert --to notebook --execute --inplace notebooks/01_exploration.ipynb   # figures : reports/figures
python src/entrainement.py         # validation croisée, reports/journal_experiences.csv (J4, environ 3 min)
python src/evaluation.py           # évaluation unique sur le test, reports/evaluation/ (J5)
jupyter nbconvert --to notebook --execute --inplace notebooks/02_modelisation.ipynb
jupyter nbconvert --to notebook --execute --inplace notebooks/03_evaluation.ipynb
python src/controles_retour_j1.py data/raw/wfp_food_prices_bfa.csv reports
python src/previsions_prospectives.py data/raw/wfp_food_prices_bfa.csv reports/previsions_prospectives/essai.csv
```

## Règles de travail

1. Jamais de commit direct sur `main` : une branche par tâche (`donnees/...`, `modele/...`, `docs/...`, `app/...`).
2. Toute fusion passe par une pull request relue et approuvée par un autre membre.
3. `git pull` avant de commencer ; messages de commit courts, en français, à l'impératif.
4. Un notebook = un auteur ; effacer les sorties avant de commiter, sauf pour la version livrée à un jalon, commitée exécutée de bout en bout ; le code partagé va dans `src/`.
5. Pas de données brutes, de fichiers lourds, de secrets ni de données personnelles dans Git.
6. Chaque tâche correspond à une issue du tableau Kanban (À faire, En cours, En relecture, Terminé) :
   https://github.com/users/Abdazz/projects/3
7. Chacun consigne ses activités dans `docs/journal_de_bord.md`.

## Contrôle prospectif

Le fichier `reports/previsions_prospectives/previsions_h3_2026-11_a_2027-01.csv` a été enregistré le
24/11/2026, avant la publication des prix de novembre 2026 à janvier 2027. L'historique Git en fait foi.
