# Prise en compte des retours de l'enseignant sur les jalons J2 à J5 (03/12/2026)

Retours reçus : J0 v2 (sans note), J2 19/20, J3 19/20, J4 19/20, J5 18,5/20 (dossier « RETOUR ENSEIGNANT/SahelPredict »).
Les versions corrigées des rapports portent la mention « version corrigée du 03/12/2026 » ; les versions d'origine restent dans l'historique Git.

## J0 version 2

| Remarque | Suite donnée |
|---|---|
| Ajout facultatif de « puis ajustés dans le plan de projet J2 » dans le tableau de la page 2 | Non repris : l'enseignant n'exige pas de nouvelle version ; l'ajustement est documenté dans le J2 et dans `docs/prise_en_compte_retour_J1.md` |

## J2 (plan de projet)

| Remarque | Suite donnée | Où |
|---|---|---|
| « Naïve saisonnière : 22,8 » désigne en fait la naïve corrigée de la saisonnalité | Terme corrigé partout | J2 corrigé |
| Passage de la précision visée de 22 % à 24 % non signalé | Signalé : 22 % (estimation du J2) puis 24,0 % (double de la meilleure règle sur le cumul) ; sur le test seul, 9,4 % | J2 corrigé, J5 corrigé |
| Justifier le seuil de 4 mois pour les valeurs figées | 223 suites de 3 mois sur 41 marchés (au plus 14 par marché) : un seuil de 3 neutraliserait 446 valeurs de plus, surtout des prix réellement stables ; excès net dès 4 mois | J2 corrigé, `reports/complements_retours.json` |
| Mettre à jour le registre des risques et le planning | Registre au 03/12/2026 (R4 et R5 survenus, R5 traité par repli sur la référence) ; planning prévu et réel | J2 corrigé |
| Dépôt : commits et relectures des trois membres | En cours : S. KINDO et H. MAHAMAT relisent les pull requests et font leurs propres commits | Kanban, pull requests |

## J3 (exploration)

| Remarque | Suite donnée | Où |
|---|---|---|
| Corrélation des variations mensuelles entre marché et région | Niveaux : 0,82 (0,91 si le marché entre dans la moyenne) ; variations : 0,38 ; variation régionale passée et future sur 3 mois : 0,06 | J3 corrigé, section 6 ; motive les marchés voisins du J6 |
| Part des valeurs figées par marché sur toute la période ; décision sur N'Dorola | 2,7 % en moyenne sur les 40 marchés (médiane 1,0 %) ; plus de 10 % à Nieneta, Koudougou, Yako ; N'Dorola 8,3 %, 0 % sur 24 mois : conservé (valeurs figées déjà neutralisées) ; point douteux du mil en septembre 2025 signalé | J3 corrigé, `reports/valeurs_figees_par_marche.csv` |
| Date d'en-tête et numérotation du journal de nettoyage | Date du 29/11/2026 ; les numéros sont ceux des étapes du script (les étapes 1 et 3 ne retirent aucune ligne ; une étape peut traiter deux défauts), ce que le rapport précise | J3 corrigé |

## J4 (modélisation)

| Remarque | Suite donnée | Où |
|---|---|---|
| Écrire la règle de décision modèle contre référence avant le J6 | Écrite le 03/12/2026 avant toute expérience du J6 | `notebooks/02_modelisation.ipynb` section 9, `src/amelioration.py` |
| Les écarts entre réglages sont du bruit | Neuf réglages de 24,52 à 24,79 (écart 0,27 contre un écart-type entre plis de 6,81) : dit explicitement | notebook 02, section 7 |
| Ligne TEST visible dans le journal du notebook | Masquée (lignes du J4 seulement) | notebook 02, section 8 |
| Conclusion à 4 mois | Reformulée comme à 3 mois : le modèle ne bat pas la naïve corrigée en moyenne | notebook 02 |

## J5 (évaluation)

| Remarque | Suite donnée | Où |
|---|---|---|
| Critère métier sur le test seul, avec intervalles de Wilson ; le cumul en complément | Test seul : rappel 52 % [38 ; 66], précision 11,0 % [7 ; 16] pour 9,4 % visés ; le cumul contient 96 % de validation | J5 corrigé section 5, notebook 03 |
| Nuancer « bat la naïve » | « En moyenne meilleur, différence non établie » (IC du gain [‑1,10 ; 5,64]) | J5 corrigé |
| Révision du critère technique | Critère initial maintenu et déclaré non atteint ; critère complémentaire fixé le 03/12/2026, avant le J6 (battre la naïve corrigée en validation, en moyenne et sur au moins 4 plis sur 7) | J5 corrigé, J6 |
| Biais par pli | Change de signe selon les plis comme celui des références (+22,4 en 2018-2019, ‑27,7 en 2021-2022) | J5 corrigé, notebook 03 |
| Prévisions prospectives du modèle et de la naïve corrigée | Enregistrées le 03/12/2026 (commit 095397d), puis celles du modèle livré au J7 | `reports/previsions_prospectives/` |
| Contrôle prospectif comme illustration | Présenté comme une illustration (seul novembre 2026 sera publié avant la soutenance) | J5 corrigé |
| Erreur sur N'Dorola | Le point suspect est le prix d'origine de septembre 2025 (244 FCFA/kg), pas une hausse en décembre | J5 corrigé |
| Priorités du J6 : pluie, voisins, classifieur, LSTM en dernier | Toutes testées en validation (sauf le LSTM, écarté après l'échec du MLP) ; voisins et combinaison avec la référence retenus | J6 |

## Retour J2 à J7 (11/12/2026)

Retour reçu le 11/12/2026 (« RETOUR ENSEIGNANT/J2_a_J7 ») : J2 19/20, J3 20/20, J4 19,5/20, J5 19,5/20, J6 19/20,
J7 19,5/20 (provisoire). Les documents corrigés portent la mention « version corrigée du 11/12/2026 » ; les versions
envoyées restent dans l'historique Git (étiquette v1.1) et dans le dossier d'archives des livrables.
Aucun script ne relit le test ni le lot final pour ces corrections : tous les chiffres viennent de fichiers déjà
produits (`reports/amelioration/`, `reports/evaluation/`, `reports/bilan_final/`).

| Remarque (section du retour) | Suite donnée | Où (commit) |
|---|---|---|
| J2 : backlog arrêté au 06/12 (2.1) | Backlog prolongé jusqu'au rapport final : B9 à B13, avec le responsable prévu, la date prévue et la date réelle et l'auteur effectif ; planning mis à jour (rapport final remis le 11/12) ; J2 tenu en 3 pages | `docs/J2_Plan_Projet_SahelPredict.pdf` (67d10d1) |
| J2 : répartition des commits et des relectures (2.1) | Non résolu par ces corrections : seule la pull request n° 16 vient de H. MAHAMAT ; aucune relecture de S. KINDO ni de H. MAHAMAT n'est enregistrée. Tâche B13 (relectures a posteriori, annexe C du rapport final) à faire par eux | Backlog B13 |
| J5 : alerte comparée à la naïve corrigée sur le test (2.4) | Précision de l'alerte déduite de la naïve corrigée sur le test : 5,7 % (rappel 70,5 %, seuil 3,5 % fixé en validation) ; cible « au moins le double » : 11,4 % ; non atteinte par le modèle du J5 (11,0 %) ni par celui du J6 (9,8 %) ; 9,4 % avec les deux règles du J2, chiffre aussi donné | Rapport final 4.4 et Tableau 9 ; J6 section 3 ; support de soutenance (67d10d1) ; `reports/evaluation/resultats_test.json`, `reports/amelioration/resultats_test_j6.json` |
| J5 : en-tête du notebook « sur le cumul des fenêtres » (2.4) | Corrigé : évaluation sur le test, cumul en complément ; seule la cellule Markdown a changé, aucune cellule réexécutée | `notebooks/03_evaluation.ipynb` (67d10d1) |
| J5 : « seules entrées., sur un test court » (2.4) | Phrase corrigée (« seules entrées ; ces constats reposent sur un test court ») | J5 section 7 (67d10d1) |
| J6 : « premier gain établi » trop fort (3.2 a) | Remplacé par « gain modeste et régulier en validation (intervalle [-0,01 ; 0,98], qui touche zéro), confirmé sur un test déjà consulté » ; il est dit que l'idée de la combinaison vient de l'analyse des erreurs du test au J5, que le test a été consulté deux fois (J5, puis J6 le 03/12/2026 à 22 h 05) et que c'est le lot final qui tranche (défavorable : 43,22 contre 42,81) ; « ne doit rien au hasard » limité à l'effet de la combinaison | J6 sections 3 et 5 ; rapport final résumé, 4.1, 4.2, 4.3, 9 ; support de soutenance, diapositives 6 et 11 (67d10d1) |
| J6 : colonne « Gain » différente de l'écart des MAE (3.2 b) | Légende ajoutée : la MAE affichée est la moyenne des 7 plis, le gain est calculé sur les 9 146 cas des 84 mois de cible (plis de 1 186 à 1 428 cas), d'où +0,48 contre 0,41, -0,37 contre -0,43 (Random Forest du J5), -3,01 contre -3,07 (MLP). Explication vérifiée en relisant `reports/amelioration/predictions_validation_j6_h3.csv` (validation seulement) et `src/amelioration.py` (fonction `ic_gain`) | Légende du tableau du J6 ; rapport final, Tableau 6 (67d10d1) |
| J6 : alerte non comparée à la naïve corrigée sur le test (3.2 c) | Voir la ligne J5 ci-dessus : critère métier déclaré non atteint (rappel et précision) | J6 section 3 ; rapport final Tableau 9 (67d10d1) |
| J6 : délai de CHIRPS affirmé sans mesure (3.2 d) | Source citée : page CHIRPS v3 du Climate Hazards Center (consultée le 11/12/2026), produit définitif « généralement la troisième semaine du mois suivant » ; délai de mise en ligne de l'indicateur HDX non mesuré ; la pluie n'entre pas dans le modèle livré | J6 section 1 (67d10d1) |
| J6 et J7 : seuil d'alerte de 6,5 % à 5,5 % non expliqué (3.2 d, 4.2) | Dit explicitement : même règle (plus grand seuil gardant un rappel d'au moins 50 % en validation), appliquée au modèle du J6 | J6 section 2 ; rapport final 3.5 et annexe A ; `docs/fiche_modele.md` (67d10d1, 37c9b84) |
| J7 : vidéo de démonstration non jointe (4.2) | Vidéo produite le 10/12/2026 (`SahelPredict_demo_J7.mp4`, 1 min 57 s, voix de synthèse déclarée en annexe B du rapport final), dans le dossier des livrables du J7 ; elle n'est pas versionnée dans le dépôt. Son envoi à l'enseignant est à confirmer par l'équipe | Livrables J7 |
| J7 : code non joint, note provisoire (4.2) | Le dépôt est consultable à l'étiquette v1.0 (prototype) et v1.1 (rapport final) ; l'accès de l'enseignant au dépôt privé est à vérifier par l'équipe | Dépôt |
| J7 : fiche du modèle (seuil, critère métier, régions) (4.2) | Fiche complétée : passage de 6,5 % à 5,5 % ; alerte en deçà du critère métier sur le test (rappel 45 % pour 50 %, précision 9,8 % pour 11,4 %) ; régions moins bien prévues que la référence : Centre-Nord sur le test du J6 (22,25 contre 21,71) ; au J5, Centre-Ouest (20,6 contre 19,7), Centre-Nord (23,4 contre 21,7) et Plateau-Central (23,4 contre 23,1). La fiche JSON générée par `src/entrainer.py` n'est pas modifiée (elle porte les empreintes des modèles ; la modifier à la main la désynchroniserait du script) | `docs/fiche_modele.md` (37c9b84) |
| J7 : seuil de surveillance de 30 FCFA/kg sous le pire pli (33) (4.2) | Dit et justifié : voulu, une année de choc doit déclencher un examen ; procédure de l'analyste (vérifier les données, comparer à la naïve corrigée, laisser jouer le repli automatique après 3 mois, pas de réentraînement précipité, consigner et prévenir) | `docs/surveillance.md` (37c9b84) |
| Rapport final : déclaration d'usage de l'IA générative (5) | Déjà présente en annexe B du rapport final du 11/12/2026 ; conservée | Rapport final, annexe B |
| Rapport final : lot final comme résultat principal (5) | Lot final lu une seule fois le 10/12/2026 à 19 h 29 (`src/bilan_final.py`, non relancé) ; le résumé et les sections 4.2, 4.3 et 9 en font désormais le résultat qui tranche | Rapport final (67d10d1) |
| Correction trouvée en relecture | Rapport final 5.3 : le cas suspect de N'Dorola est désormais décrit comme au J5 corrigé (mil à 244 FCFA/kg en septembre et octobre 2025, entre 309 et 368 : probable erreur de saisie qui fausse la prévision de décembre), et non comme une hausse en décembre | Rapport final 5.3 (67d10d1) |
