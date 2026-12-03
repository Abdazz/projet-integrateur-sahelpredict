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
