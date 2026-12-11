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

## Sources ajoutées au jalon J6 (téléchargées le 03/12/2026)

| Fichier | Source et licence | SHA-256 |
|---|---|---|
| pluie/bfa-rainfall-subnat-full.csv | CHIRPS (Climate Hazards Center, UCSB), « Burkina Faso: Rainfall Indicators at Subnational Level » (HDX, PAM), licence CC BY ; décades par région et par province, jusqu'au 21/11/2026 (valeurs provisoires « prelim » non utilisées) | 6135a650d52611c3c94181018a12480edf9d567a11dda73eb83017e67245581d |
| limites/bfa_admin_boundaries.geojson.zip | « Burkina Faso - Subnational Administrative Boundaries » (COD-AB, HDX, OCHA), licence CC BY-IGO ; seul `bfa_admin2.geojson` (provinces) est utilisé | d5e37231141f0f1e838c0c7329a621e79639f7b8078aef0f20c1bb5782805893 |
| limites/bfa_admin2.geojson | extrait de l'archive ci-dessus | 2987cb8bb6847d0d7a64a349d63e90c8112100e46d4844c6e36c6537a79c86f7 |

Mise à jour du 11/12/2026 : l'archive des limites n'est plus disponible à cette adresse (404) et le fichier publié
aujourd'hui sur HDX diffère (empreinte de `bfa_admin2.geojson` f01c37f8…, propriété `adm2_pcode_old` supprimée).
`src/telecharger_donnees.py` restitue donc `limites/bfa_admin2.geojson` à partir de la copie exacte du J6 versionnée
dans `data/reference/limites/` (empreinte vérifiée) ; l'archive zip n'est plus enregistrée dans `data/raw`.

Ces fichiers servent aux expériences du J6 (`src/variables_j6.py`). Le modèle livré au J7 n'utilise pas la pluie :
le prototype n'a besoin que de `data/processed/prix_cereales_mensuels.csv`.
