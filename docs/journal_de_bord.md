# Journal de bord de l'équipe SahelPredict

Chaque membre ajoute ses propres lignes, sur sa branche et par pull request relue. Une ligne par activité
significative : date, auteur, ce qui a été fait, résultat vérifiable (fichier, commit, issue).

## Décisions d'équipe

| Date | Décision | Mode |
|---|---|---|
| 03/11/2026 | Charte d'équipe adoptée ; sujet n° 1 (prix des céréales) préféré, sujet n° 2 (ravageurs du maïs) en repli | Signature des trois membres |
| 17/11/2026 | Périmètre du J1 : mil, sorgho blanc, maïs blanc, prix de détail, 43 marchés, horizon d'un mois | Accord de l'équipe |
| 24/11/2026 | Après le retour sur le J1 : horizon de 3 mois (second modèle à 4 mois), seuil de 4 mois pour les valeurs figées, 40 marchés, critères technique et métier, intervalle à 80 %, contrôle prospectif, stockage en fichiers versionnés, démonstration protégée par mot de passe (détail : docs/prise_en_compte_retour_J1.md) | Unanimité (3 voix sur 3) |
| 03/12/2026 | Critère technique : le critère initial du J2 (MAE au plus 0,85 fois la naïve) est maintenu et déclaré non atteint ; critère complémentaire, fixé avant le J6 : battre la naïve corrigée de la saisonnalité en validation, en moyenne et sur au moins 4 plis sur 7 | Décision de l'équipe transmise par le chef de projet |
| 03/12/2026 | Règle de décision du prototype (proposée par l'enseignant) : si le meilleur modèle ne bat pas la naïve corrigée en validation (en moyenne et sur au moins 4 plis sur 7), le prototype affiche la référence et le modèle n'est présenté qu'en comparaison | Décision de l'équipe transmise par le chef de projet |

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
| 03/12/2026 | A. A. ZOROM | Retours de l'enseignant sur J0 v2, J2, J3, J4 et J5 pris en compte : compléments calculés, rapports J2, J3, J5 et notebooks 02 et 03 corrigés | docs/prise_en_compte_retours_J2_J5.md, src/complements_retours.py |
| 03/12/2026 | A. A. ZOROM | Prévisions prospectives du modèle du J5 et de la naïve corrigée enregistrées (novembre 2026 à janvier 2027) | reports/previsions_prospectives/, commit fddfceb |
| 03/12/2026 | A. A. ZOROM | J6 : pluie CHIRPS, marchés voisins, Gradient Boosting, MLP, combinaisons avec la référence, classifieur des hausses ; règle de décision remplie par (Gradient Boosting + voisins + naïve corrigée) / 2 (23,68 contre 24,09, 6 plis sur 7) ; seconde utilisation déclarée du test à 22 h 05 (21,67 contre 22,91) ; atelier de la séance 7 refait | src/variables_j6.py, src/amelioration.py, src/evaluation_j6.py, notebooks 04 et 05, rapport J6 |
| 03/12/2026 | A. A. ZOROM | J7 : modèles livrés, fiche du modèle, API, tableau de bord protégé, 13 tests, Dockerfile (image construite et testée), surveillance, script de la vidéo | src/entrainer.py, src/predire.py, src/api.py, app/interface.py, tests/, docs/ |
| 10/12/2026 | A. A. ZOROM | Exception à la règle de relecture : pull request n° 15 (J6, J7 et corrections des retours J2 à J5) fusionnée sans relecture, à la demande de A. A. ZOROM ; relecture a posteriori demandée aux deux autres membres | Pull request n° 15 |
| 10/12/2026 | A. A. ZOROM | Rapport final et support de soutenance : lot final (cibles d'octobre 2026) lu une seule fois à 19 h 29 par src/bilan_final.py avec le modèle livré v1.0 (MAE 43,22 contre 42,81 pour la naïve corrigée : résultat négatif déclaré) ; audits d'importance par permutation, de robustesse et de coût sur le pli 2024-2025 (MAE de contrôle 28,23, identique au J6) | src/bilan_final.py, reports/bilan_final/, reports/Rapport_Final_SahelPredict.pdf |
| 11/12/2026 | A. A. ZOROM | Pull request n° 16 de H. MAHAMAT (fiche du modèle, contrôle sur le lot final) relue et fusionnée par A. A. ZOROM ; exception à la règle de relecture : pull request du rapport final fusionnée sans relecture par un autre membre, à la demande de A. A. ZOROM, après l'envoi du dernier jalon ; étiquette v1.1 | Pull requests n° 16 et n° 17 |
| 11/12/2026 | A. A. ZOROM | Suite du retour de l'enseignant sur les jalons J2 à J7 : rapport final, support de soutenance, rapports J2, J5 et J6 corrigés (version du 11/12/2026), en-tête du notebook 03, fiche du modèle et surveillance complétées ; aucun script ne relit le test ni le lot final ; branche locale zorom/corrections-retour-j2-j7, non poussée, à relire par S. KINDO ou H. MAHAMAT | docs/prise_en_compte_retours_J2_J5.md (section « Retour J2 à J7 »), commits 67d10d1 et 37c9b84 |
| 11/12/2026 | A. A. ZOROM | Exceptions à la règle de relecture, décidées par A. A. ZOROM pour tenir les échéances : pull requests n° 14 (noms anglais des modèles, J4 et J5) et n° 17 à 22 (rapport final et support de soutenance, suite du retour J2 à J7 dont la branche zorom/corrections-retour-j2-j7, annexe C, mentions de version, plateforme web, contributions et journal) fusionnées sans relecture par un autre membre ; la pull request n° 16 de H. MAHAMAT a été relue par A. A. ZOROM avant sa fusion ; toutes les exceptions sont désormais consignées ; étiquettes v1.1 à v1.6 | Pull requests n° 14 et 17 à 22, n° 16 (revue approuvée) |
| 11/12/2026 | A. A. ZOROM | Retour de l'enseignant sur le rapport final (18,5/20) : annexe C réécrite avec preuves, vidéo de la plateforme transmise par lien, cible du critère métier à 11,4 %, conclusion alignée, pli 2018-2019 chiffré, Tableaux 7 à 9 remis en page, support de soutenance (diapositives 6, 7, 9, 10, 11) ; licence MIT adoptée ; exception à la règle de relecture : pull request fusionnée sans relecture par un autre membre, décision de A. A. ZOROM ; étiquette v1.7 | `LICENSE`, docs/prise_en_compte_retours_J2_J5.md (section « Retour sur le rapport final »), reports/Rapport_Final_SahelPredict.pdf, reports/Soutenance_SahelPredict.pptx |
| 11/12/2026 | A. A. ZOROM | Rapport final : écrans de la plateforme web ajoutés en section 6.4 (Figure 8 : accueil de la réunion et fiche de Boromo ; démonstration locale, version lot 3, compte temporaire de démonstration puis base restaurée à l'identique) ; tableau des licences déplacé en annexe E pour tenir les 20 pages ; exception à la règle de relecture : pull request fusionnée sans relecture par un autre membre, décision de A. A. ZOROM ; étiquette v1.8 | reports/Rapport_Final_SahelPredict.pdf |
| 11/12/2026 | A. A. ZOROM | Rapport final : Figure 7 remplacée par la liste des prévisions de la plateforme web (mode sombre, démonstration locale, version lot 3) ; le tableau de bord Streamlit, prototype évalué au J7 (étiquette v1.0), est conservé en annexe F (Figure 10) avec la description de son usage ; corps toujours de 20 pages ; exception à la règle de relecture : pull request fusionnée sans relecture par un autre membre, décision de A. A. ZOROM ; étiquette v1.9 | reports/Rapport_Final_SahelPredict.pdf |

## Rétrospectives (samedi, 10 minutes)

Modèle : ce qui a bien marché ; ce qui a posé problème ; ce que l'on change au prochain sprint.

| Sprint | Date | Bien marché | Problèmes | Changements |
|---|---|---|---|---|
| S3 (J2) | 28/11/2026 | à remplir en réunion | à remplir en réunion | à remplir en réunion |
