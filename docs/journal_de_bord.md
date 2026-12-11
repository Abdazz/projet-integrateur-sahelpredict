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
| 11/12/2026 | A. A. ZOROM | Plateforme web, lot 1 : API FastAPI et base PostgreSQL, site Next.js, pile Docker complète (db, mailpit, api, web), tests de bout en bout (parcours, accessibilité WCAG 2.2 AA, mobile, réseau limité) et mesures Lighthouse ; code produit avec l'assistance d'une IA (Claude), relu et vérifié tâche par tâche avant intégration ; démonstration locale seulement | plateforme/, plateforme/README.md |
| 11/12/2026 | A. A. ZOROM | Plateforme web, lot 2 : publication mensuelle en étapes contrôlées, statut des publications, suivi de la fiabilité, tableau de surveillance, journal d'audit et administration des comptes ; code produit avec l'assistance d'une IA (Claude), relu et vérifié tâche par tâche avant intégration ; démonstration locale seulement | plateforme/, plateforme/README.md |
| 11/12/2026 | A. A. ZOROM | Plateforme web, lot 3 : marchés suivis et notification des publications par courriel ; code produit avec l'assistance d'une IA (Claude), relu et vérifié tâche par tâche avant intégration ; démonstration locale seulement | plateforme/, plateforme/README.md |

## Rétrospectives (samedi, 10 minutes)

Modèle : ce qui a bien marché ; ce qui a posé problème ; ce que l'on change au prochain sprint.

| Sprint | Date | Bien marché | Problèmes | Changements |
|---|---|---|---|---|
| S3 (J2) | 28/11/2026 | à remplir en réunion | à remplir en réunion | à remplir en réunion |
| 11/12/2026 | A. A. ZOROM | Préparation de la mise en ligne de la plateforme (tâches 1 à 7) : réglages de production contrôlés, courriels désactivés tant que le SMTP n'est pas configuré, composition de production, déploiement par archive Git avec retour arrière, site Apache et répétition de la chaîne, sauvegarde avant chaque déploiement (sauvegardes nocturnes et restauration reportées), codes de sortie des tâches de courriels et de purge, scripts de planification prêts mais non installés, documentation d'exploitation ; code produit avec l'assistance d'une IA (Claude), relu et vérifié tâche par tâche ; accès réservé à l'équipe et à l'enseignant, aucune mise en ligne publique à ce stade | plateforme/deploiement/, plateforme/deploiement/README.md |
