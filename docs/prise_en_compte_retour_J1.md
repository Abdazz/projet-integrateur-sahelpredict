# Prise en compte du retour de l'enseignant sur le J1

Retour reçu le 19/11/2026 : fiche de cadrage notée 17/20, validée sous deux réserves majeures.
Contrôles réalisés le 24/11/2026 sur le fichier complet du PAM (59 705 relevés, janvier 1992 à octobre 2026).
Scripts : `src/controles_retour_j1.py` ; résultats : `reports/controles_retour_j1.json` ;
historique des mises en ligne : `reports/hdx_calendrier_publication.json`.

## 1. Décalage de publication et horizon réel (réserve majeure)

**Méthode.** L'API de HDX (`package_activity_list`) conserve l'historique des mises à jour du jeu, avec pour
chacune la période couverte. On en déduit la date à laquelle chaque mois de relevés est apparu.

**Résultats.**

- Le jeu est mis à jour chaque semaine (le dimanche).
- Sur 51 mois observés depuis 2021, un mois apparaît en médiane 35 jours après la date du relevé (le 15),
  au minimum 21 jours et au maximum 69 jours ; 80 % des mois sont publiés sous 43 jours.
- Des interruptions existent (fin 2024, décembre 2025 à février 2026).
- Septembre 2026 a été mis en ligne le 18/10/2026, octobre 2026 le 22/11/2026.
- Entre fin 2022 et début 2024, la période déclarée par HDX pointe vers le futur : ces points sont écartés.

**Horizon utile.** Réunion de programmation la première semaine du mois M, pour le mois M+1. Sur les
33 mois observés depuis mars 2024, l'écart entre le mois visé et le dernier mois publié vaut 3 mois dans
21 cas, 4 mois dans 8 cas et 5 à 7 mois dans 4 cas (interruptions).

**Décision.** Horizon de 3 mois au cœur du projet ; second modèle à 4 mois ; au-delà, le tableau de bord
n'affiche pas de prévision et signale que les données sont trop anciennes. Toutes les entrées sont prises
au dernier mois publié.

**Contrôle des révisions.** Les 360 valeurs de l'échantillon joint au J1 (version de septembre) sont
identiques dans la version d'octobre : aucune révision constatée.

## 2. Valeurs figées (réserve majeure)

**Constat de l'enseignant vérifié.** À Dori, le maïs reste à 290 FCFA/kg et le sorgho à 264 FCFA/kg de
mars à septembre 2026 ; 47 % des prix de Dori de la période de test sont identiques au mois précédent,
contre 0 à 3 % sur les quatre autres marchés de l'échantillon. La colonne `priceflag` vaut « actual »
pour tous les relevés : elle ne permet pas de repérer ces valeurs.

**Extension aux 43 marchés (2015 à octobre 2026).** Nombre de suites de prix identiques consécutifs :

| Longueur (mois) | 2 | 3 | 4 | 5 | 6 | 7 et plus |
|---|---|---|---|---|---|---|
| Suites | 1 160 | 223 | 68 | 34 | 16 | 22 |

La plus longue dure 15 mois (N'Dorola, mil, 2019-2020). Si les répétitions étaient fortuites, le nombre de
suites décroîtrait de façon géométrique (rapport observé de 0,19 entre 2 et 3 mois) : on attendrait environ
42 suites de 4 mois et 8 de 5 mois. L'excès apparaît dès 4 mois et devient massif à partir de 5. Seuil
retenu : 4 mois. Les gels se concentrent entre 2016 et 2020, souvent pendant la soudure ; leur cause
(relevés interrompus, prix reportés) n'est pas établie.

**Traitement.** Dans une suite d'au moins 4 mois, les valeurs qui suivent la première sont mises en
manquant et signalées (575 valeurs). Un marché est exclu si plus de 10 % de ses valeurs des 24 derniers
mois sont dans ce cas.

**Pourquoi ne pas appliquer la règle des 3 mois avec le critère de complétude du J1 ?** Elle ne laisserait
que 17 marchés sur 43, ce qui détruirait le projet pour des répétitions en partie fortuites.

**Résultat.** 40 marchés retenus ; sortent Dori (16,7 % de valeurs neutralisées sur 24 mois), Tougan
(13,9 %) et Kongoussi (12,5 %). La région du Sahel n'est plus couverte : l'outil sera le moins fiable là où
l'insécurité alimentaire est la plus forte, ce qui sera affiché dans le tableau de bord et le rapport.

| Seuil | Suites signalées | Valeurs neutralisées | Marchés retenus | Marchés exclus |
|---|---|---|---|---|
| 3 mois | 363 | 1 021 | 39 | Dori, Kongoussi, Namouno (CBM), Tougan |
| 4 mois (retenu) | 140 | 575 | 40 | Dori, Kongoussi, Tougan |
| 5 mois | 72 | 371 | 41 | Dori, Kongoussi |

## 3. Modèle de référence à l'horizon réel et validation sur plusieurs périodes

MAE en FCFA/kg sur 40 marchés, cibles d'octobre à septembre :

| Fenêtre | Évolution des prix | Naïve h = 1 | Naïve h = 3 | Naïve saisonnière h = 3 | Naïve h = 4 |
|---|---|---|---|---|---|
| 2018-2019 | baisse de 17 % | 10,4 | 21,2 | 19,1 | 25,1 |
| 2021-2022 | hausse de 52 % | 16,2 | 36,0 | 34,0 | 44,3 |
| 2025-2026 | baisse de 6 % | 12,2 | 24,4 | 22,8 | 30,4 |

La naïve corrigée de la saisonnalité (indices mensuels appris avant chaque fenêtre) fait mieux que la naïve
dans presque toutes les fenêtres : la saisonnalité existe, et la mauvaise performance de la naïve
saisonnière simple au J1 tenait à la baisse des prix de la période de test.

**Critère technique.** MAE à 3 mois d'au plus 20,7 FCFA/kg sur 2025-2026 (15 % de moins que la naïve),
et inférieure à celle de la naïve sur 2018-2019 et 2021-2022.

## 4. Alertes de hausse

**Seuil.** Hausse de plus de 20 % entre le dernier prix publié et le prix à 3 mois (seuil du J0). Une telle
hausse réduit d'un sixième la quantité de céréales qu'achète un transfert monétaire de montant fixe.

**Fréquence.** 1 264 cas sur 12 386 (10,2 %) sur les fenêtres 2017-2018 à 2025-2026 ; 43 sur 1 419 (3,0 %)
en 2025-2026.

**Règles de référence** (cumul des fenêtres) :

| Règle | Rappel | Précision |
|---|---|---|
| Naïve (aucune alerte) | 0 % | sans objet |
| Hausse le mois précédent | 54 % | 11 % |
| Mois de soudure (cible de juin à septembre) | 35 % | 11 % |

**Critère métier.** Rappel d'au moins 50 % et précision d'au moins 22 %, soit le double de la précision
des règles de référence. L'objectif du J1 (« une alerte juste sur deux ») est abandonné : il est irréaliste
quand l'événement ne concerne que 3 à 10 % des cas.

## 5. Autres remarques

| Remarque | Prise en compte | Où |
|---|---|---|
| Intervalle de prédiction | Intervalle à 80 % par quantiles 10 % et 90 % des erreurs relatives de validation, par céréale et par horizon ; couverture et largeur mesurées | J2, mesure au J5 |
| Jeu de la Banque mondiale | Présenté comme des estimations issues d'un modèle, non indépendantes des relevés du PAM | J2, J3 |
| Nom « Ouagadougo (Sankaryare) » | Harmonisé par une table de correspondance lors du nettoyage | J3 |
| Stabilité d'admin1 | Vérifiée : 13 régions, codage stable sur toute la période | Fait |
| Diffusion « réservée aux acteurs humanitaires » | Démonstration seulement ; accès au tableau de bord protégé par mot de passe | J2, J7 |
| Stockage minimal | Fichiers versionnés dans data/processed, base SQLite en option | J2 |
| Section 4.1 du J0 | Note de renvoi au J1 et au J2 ajoutée (version 2 jointe au J2) | Fait |
| Contrôle prospectif | Prévisions naïves de novembre 2026 à janvier 2027 enregistrées le 24/11/2026 dans `reports/previsions_prospectives/` ; les prévisions des modèles y seront ajoutées au J4, avant la publication des prix | J2, J4, J9 |
| Correction du J1 | 96 hausses mensuelles de plus de 10 % annoncées ; 93 au sens strict, 3 cas étant exactement à +10 % | Fait |
