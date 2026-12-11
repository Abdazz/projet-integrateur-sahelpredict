# Limites administratives de référence (provinces du Burkina Faso)

Ce dossier conserve la copie exacte des limites des provinces utilisée au jalon J6 pour rattacher chaque marché
à sa province (`src/variables_j6.py`, propriété `adm2_pcode_old`, code de province de 2018 commun aux données de
pluie CHIRPS).

| Élément | Valeur |
|---|---|
| Fichier versionné | `bfa_admin2_cod-ab.geojson.gz` (compression gzip, 4,4 Mo) |
| Fichier restitué | `data/raw/limites/bfa_admin2.geojson` (17,4 Mo, 47 provinces) |
| SHA-256 du fichier décompressé | `2987cb8bb6847d0d7a64a349d63e90c8112100e46d4844c6e36c6537a79c86f7` |
| Source | OCHA, « Burkina Faso - Subnational Administrative Boundaries » (COD-AB), publié sur HDX : https://data.humdata.org/dataset/cod-ab-bfa |
| Fichier d'origine | `bfa_admin2.geojson`, extrait de l'archive `bfa_admin_boundaries.geojson.zip` (SHA-256 de l'archive : `d5e37231141f0f1e838c0c7329a621e79639f7b8078aef0f20c1bb5782805893`) |
| Version des limites | `version` = v03, `valid_on` = 2025-08-01 |
| Date de téléchargement | 03/12/2026 |
| Licence | Creative Commons Attribution for Intergovernmental Organisations (CC BY-IGO) ; attribution : OCHA (Bureau de la coordination des affaires humanitaires des Nations unies) |

## Pourquoi une copie versionnée

Le fichier publié sur HDX a changé après le jalon J6 : l'ancienne ressource renvoie une erreur 404 et la ressource
actuelle (`ba54ac5b-d7ec-442b-b4ba-93681605ba31`) a une autre empreinte et ne contient plus la propriété
`adm2_pcode_old`. Sans cette copie, `src/amelioration.py` et le notebook `04_amelioration` ne se reproduisent pas
(constat de la reproduction à froid du 11/12/2026).

## Utilisation

`python src/telecharger_donnees.py` essaie d'abord la ressource HDX actuelle ; si le téléchargement échoue ou si
l'empreinte du fichier `bfa_admin2.geojson` obtenu diffère de celle ci-dessus, le script restitue
`data/raw/limites/bfa_admin2.geojson` à partir de cette copie et vérifie son empreinte. Restitution à la main :

```
gunzip -c data/reference/limites/bfa_admin2_cod-ab.geojson.gz > data/raw/limites/bfa_admin2.geojson
sha256sum data/raw/limites/bfa_admin2.geojson
```

Ne jamais modifier ce fichier : il est la référence du J6.
