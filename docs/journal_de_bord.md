# Journal de bord de l'équipe SahelPredict

Chaque membre ajoute ses propres lignes, sur sa branche et par pull request relue. Une ligne par activité
significative : date, auteur, ce qui a été fait, résultat vérifiable (fichier, commit, issue).

## Décisions d'équipe

| Date | Décision | Mode |
|---|---|---|
| 03/11/2026 | Charte d'équipe adoptée ; sujet n° 1 (prix des céréales) préféré, sujet n° 2 (ravageurs du maïs) en repli | Signature des trois membres |
| 17/11/2026 | Périmètre du J1 : mil, sorgho blanc, maïs blanc, prix de détail, 43 marchés, horizon d'un mois | Accord de l'équipe |
| 24/11/2026 | Après le retour sur le J1 : horizon de 3 mois (second modèle à 4 mois), seuil de 4 mois pour les valeurs figées, 40 marchés, critères technique et métier, intervalle à 80 %, contrôle prospectif, stockage en fichiers versionnés, démonstration protégée par mot de passe (détail : docs/prise_en_compte_retour_J1.md) | Unanimité (3 voix sur 3) |

## Activités

| Date | Membre | Activité | Résultat vérifiable |
|---|---|---|---|
| 03/11/2026 | Équipe | Jalon J0 : charte et pré-propositions déposées | Note : 10/10 |
| 17/11/2026 | Équipe | J0 corrigé, fiche de cadrage J1 et échantillon de données envoyés | docs/J1_Fiche_Cadrage_SahelPredict.pdf |
| 19/11/2026 | Équipe | Retour de l'enseignant reçu : J1 noté 17/20, validé sous deux réserves | docs/prise_en_compte_retour_J1.md |
| 24/11/2026 | A. A. ZOROM | Contrôles du retour J1 sur les données complètes : calendrier de publication, valeurs figées, naïves de 1 à 4 mois, alertes | src/controles_retour_j1.py, reports/controles_retour_j1.json |
| 24/11/2026 | A. A. ZOROM | Prévisions prospectives naïves enregistrées pour novembre 2026 à janvier 2027 | reports/previsions_prospectives/ |
| 24/11/2026 | A. A. ZOROM | Plan de projet J2 rédigé ; dépôt initialisé ; backlog B1 à B8 en issues ; tableau Kanban créé | Pull request n° 1, issues 2 à 9, projet n° 3 |
| 24/11/2026 | A. A. ZOROM | Exception à la règle de relecture : pull requests n° 1 et n° 10 fusionnées sans relecture le soir de l'échéance du J2, les autres membres n'ayant pas encore accès au dépôt ; relecture a posteriori demandée (tâche B1) | Pull requests n° 1 et n° 10 |
| 29/11/2026 | Équipe | Calendrier resserré : deux séances restantes (mardi 01/12 et vendredi 04/12), deux jalons 48 h avant chacune ; J3, dû avec le J2, remis en retard avec J4 et J5 | Courriel à l'enseignant |
| 29/11/2026 | A. A. ZOROM | J3 : script de nettoyage (40 marchés, 575 valeurs figées neutralisées), notebook d'exploration, rapport de 5 pages | src/nettoyage.py, notebooks/01_exploration.ipynb, reports/J3_Rapport_Exploration_SahelPredict.pdf |
| 29/11/2026 | A. A. ZOROM | J4 : variables sans fuite, 3 références, 6 pipelines en validation croisée chronologique, réglage ; aucun ne bat la naïve corrigée de la saisonnalité en moyenne | src/variables.py, src/entrainement.py, notebooks/02_modelisation.ipynb, reports/journal_experiences.csv |
| 29/11/2026 | A. A. ZOROM | J5 : test utilisé une seule fois (21 h 18) ; MAE 22,39 contre 22,91 pour la meilleure référence, gain non significatif ; critères technique et métier non atteints | src/evaluation.py, notebooks/03_evaluation.ipynb, reports/J5_Rapport_Evaluation_SahelPredict.pdf |
| 29/11/2026 | A. A. ZOROM | Exception à la règle de relecture : pull requests n° 11 (J3), n° 12 (J4 et J5) et n° 13 (PDF en Times New Roman) fusionnées sans relecture le soir de l'échéance ; relecture a posteriori demandée aux deux autres membres | Pull requests n° 11 à 13 |

## Rétrospectives (samedi, 10 minutes)

Modèle : ce qui a bien marché ; ce qui a posé problème ; ce que l'on change au prochain sprint.

| Sprint | Date | Bien marché | Problèmes | Changements |
|---|---|---|---|---|
| S3 (J2) | 28/11/2026 | à remplir en réunion | à remplir en réunion | à remplir en réunion |
