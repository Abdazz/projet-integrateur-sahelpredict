# Données brutes

Source : Programme alimentaire mondial (PAM), « Burkina Faso - Food Prices », publié sur HDX
(https://data.humdata.org/dataset/wfp-food-prices-for-burkina-faso), licence CC BY-IGO.

Les fichiers CSV ne sont pas versionnés. Pour les obtenir : `python src/telecharger_donnees.py`.

Version utilisée pour le plan de projet (téléchargée le 24/11/2026) :

| Fichier | Contenu | SHA-256 |
|---|---|---|
| wfp_food_prices_bfa.csv | 59 705 relevés, janvier 1992 à octobre 2026 | e234e8bbace7aa1b9771ae4461fb1124947b1c57c1f6a20aaa681ec879c054e9 |
| wfp_markets_bfa.csv | 67 marchés | 2250621660b351e4ec0bb3c86184f20c979bc9ab69577f7dbd98b1f5a6384de8 |

Le PAM met le fichier à jour chaque semaine ; un mois de relevés apparaît en médiane 35 jours
après la date du relevé (le 15 du mois). Ne jamais modifier ces fichiers : toute transformation
passe par un script de `src/` qui écrit dans `data/processed/`.
