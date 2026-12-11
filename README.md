# SahelPredict : prévision du prix des céréales au Burkina Faso

Projet intégrateur du Master 1 Intelligence Artificielle, Université Aube Nouvelle (U-AUBEN), Ouagadougou,
année 2025-2026. Enseignant : Dr NKUNA WA NKUNA Charles. Version 1.10 (étiquette v1.10, 11/12/2026) ; le prototype
évalué au jalon J7 est l'étiquette v1.0 (04/12/2026).

## Objectif

Aider l'analyste de la sécurité alimentaire (ONG, PAM, SONAGESS) à décider, chaque début de mois M, quels marchés
inscrire dans la programmation du mois M + 1 (vente à prix social, renforcement des transferts monétaires).
Le prototype prévoit le prix de détail du mil, du sorgho blanc et du maïs blanc sur 40 marchés, **3 mois après le
dernier mois publié par le PAM** (4 mois en cas de retard de publication ; aucune prévision au-delà), avec un
intervalle à 80 % et une alerte de hausse.

**Modèle livré** : moyenne à poids égaux d'un Gradient Boosting (prix passés du marché, de sa région et de ses trois
marchés voisins) et de la naïve corrigée de la saisonnalité. Erreur moyenne à 3 mois sur le test (octobre 2025 à
septembre 2026) : **21,7 FCFA/kg**, contre 22,9 pour la naïve corrigée et 24,4 pour la naïve (gain sur la naïve
corrigée : 1,24 FCFA/kg, IC 95 % [0,42 ; 2,13]). Fiche du modèle : `modeles/fiche_modele.json` et `docs/fiche_modele.md`.

## 1. Installer (Python 3.12)

Prérequis : Git et Python 3.12 (versions exactes testées : Python 3.12.3, bibliothèques de `requirements.txt`).

```
git clone --branch v1.10 https://github.com/Abdazz/projet-integrateur-sahelpredict.git
cd projet-integrateur-sahelpredict        # dossier créé par git clone
python3 -m venv .venv                    # Windows : py -3.12 -m venv .venv
source .venv/bin/activate                # Windows : .venv\Scripts\activate
python -m pip install -r requirements.txt   # environ 1 min
python -m pytest                         # 13 tests doivent passer (environ 15 s)
```

Sous Linux, la commande `python` n'existe souvent qu'une fois l'environnement activé : créer l'environnement avec
`python3`. **Toutes les commandes qui suivent se lancent depuis la racine du dépôt** (le dossier
`projet-integrateur-sahelpredict`), environnement activé.

## 2. Utiliser le prototype

Les modèles (`modeles/`) et les données préparées (`data/processed/prix_cereales_mensuels.csv`) sont fournis : aucun
téléchargement n'est nécessaire. Ouvrir deux terminaux, activer l'environnement dans chacun, se placer à la racine
du dépôt (sinon `src.api` est introuvable).

Terminal 1, API :

```
export SAHELPREDICT_CLE_API="choisir-une-cle-longue"         # Windows : set SAHELPREDICT_CLE_API=...
uvicorn src.api:app --port 8000                              # documentation : http://localhost:8000/docs
```

Terminal 2, tableau de bord :

```
export SAHELPREDICT_MOT_DE_PASSE="choisir-un-mot-de-passe"   # Windows : set SAHELPREDICT_MOT_DE_PASSE=...
streamlit run app/interface.py --server.port 8501 --server.headless true   # http://localhost:8501
```

L'option `--server.headless true` évite que Streamlit demande une adresse électronique ou tente d'ouvrir un
navigateur (machine sans écran, serveur) ; ouvrir ensuite l'adresse indiquée. Si un port est occupé, en choisir un
autre (`--port 8010`, `--server.port 8510`). Arrêter chaque serveur par Ctrl+C.

Exemple d'appel de l'API (dans un troisième terminal, après le même `export SAHELPREDICT_CLE_API=...`) :

```
curl -X POST http://localhost:8000/predire -H "Content-Type: application/json" -H "X-Cle-API: $SAHELPREDICT_CLE_API" \
     -d '{"marche": "Kaya", "cereale": "mil", "mois_reunion": "2026-12"}'
```

La réponse donne le mois cible, l'horizon, le dernier prix publié, la prévision, l'intervalle à 80 %, la variation
prévue, l'alerte et deux repères (naïve corrigée de la saisonnalité, naïve). Une demande invalide (marché non
couvert, céréale inconnue, mois mal écrit, données trop anciennes) renvoie le code 422 et un message ; une demande
sans en-tête `X-Cle-API` valide renvoie 401. Diffusion réservée aux acteurs humanitaires (décision du J2) : le
tableau de bord demande un mot de passe et l'API une clé ; sans clé configurée sur le serveur, l'API refuse toute
prévision (code 503).

Avec Docker (image construite et testée au J7, non retestée depuis) : `docker build -t sahelpredict:1.10 .` puis
`docker run -p 8000:8000 -e SAHELPREDICT_CLE_API=... sahelpredict:1.10` (tableau de bord : voir la fin du `Dockerfile`).

## 3. Reproduire le modèle livré

```
python src/entrainer.py                  # recrée modeles/modele_h3.joblib, modele_h4.joblib et fiche_modele.json (moins de 10 s)
python -m pytest
```

`src/entrainer.py` lit le choix du J6 (`reports/amelioration/`). Les deux modèles recréés sont identiques octet pour
octet à ceux du dépôt ; `git diff` ne doit montrer que `modeles/fiche_modele.json`, et seulement trois champs : la
date d'entraînement, le commit et `brut_sha256` (empreinte du fichier brut des prix, `null` tant que
`python src/telecharger_donnees.py` n'a pas été lancé). Pour revenir à la version publiée :
`git checkout -- modeles/fiche_modele.json`.

## 4. Tout refaire depuis les données brutes

**Attention : ces scripts réécrivent des fichiers versionnés.** Travailler sur une copie du dépôt ou sur une branche
(`git switch -c essai-reproduction`), puis comparer avec `git diff --stat` et revenir aux versions publiées par
`git checkout -- reports/ modeles/ data/processed/`.

```
python src/telecharger_donnees.py   # data/raw : prix et marchés du PAM, pluie CHIRPS, limites des provinces (2 à 3 min)
python src/nettoyage.py             # J3 : data/processed + reports/journal_nettoyage.csv (quelques secondes)
python src/entrainement.py          # J4 : validation croisée (3 à 4 min)
python src/amelioration.py          # J6 : variables, modèles, combinaisons, règle de décision (environ 2 min)
python src/entrainer.py             # J7 : modèles livrés
python -m pytest
```

- `src/telecharger_donnees.py` affiche l'empreinte SHA-256 de chaque fichier (à comparer avec `data/raw/README.md`).
  Pour les limites des provinces, le fichier publié sur HDX a changé après le J6 (ancienne adresse en 404, propriété
  `adm2_pcode_old` supprimée) : le script essaie la ressource HDX actuelle puis, si elle échoue ou diffère, restitue
  la copie exacte du J6 versionnée dans `data/reference/limites/` et vérifie son empreinte (message affiché dans les
  deux cas ; les autres téléchargements ne sont pas interrompus).
- `src/entrainement.py` **remplace** `reports/journal_experiences.csv` par les 22 expériences du J4 et réécrit
  `reports/modelisation/` (résultats identiques au dernier chiffre flottant près). `src/amelioration.py` réécrit
  `reports/amelioration/` (sauf `resultats_test_j6.json`) et ajoute ses 19 expériences au journal. Après les deux
  scripts, le journal compte 41 expériences au lieu de 43 : les deux lignes d'utilisation du test (J5 et J6),
  écrites par des scripts à ne pas relancer, disparaissent ; les MAE des 41 autres sont identiques, seuls le
  commit et les temps de calcul changent. Revenir ensuite au journal publié comme indiqué ci-dessus.
- Le PAM met ses données à jour chaque semaine : un nouveau téléchargement peut changer l'empreinte des prix et les
  données préparées, et le test `test_fiche_et_empreintes` le signale tant que `src/entrainer.py` n'a pas été relancé.

**Ne pas lancer** `src/evaluation.py` (J5), `src/evaluation_j6.py` (J6) ni `src/bilan_final.py` (rapport final) :
le test (octobre 2025 à septembre 2026) a été utilisé une première fois le 29/11/2026 à 21 h 18, une seconde fois,
déclarée, le 03/12/2026 à 22 h 05, et le lot final (cibles d'octobre 2026) lu une seule fois le 10/12/2026 à
19 h 29. Les relancer serait une nouvelle lecture de données réservées à l'évaluation et réécrirait les résultats
publiés ; ces résultats sont versionnés (section 5).

Notebooks (sorties écrites dans un dossier à part pour ne pas modifier les notebooks livrés) :

```
mkdir -p ../sorties_notebooks
for n in 01 02 03 04; do jupyter nbconvert --to notebook --execute notebooks/${n}_*.ipynb --output-dir ../sorties_notebooks; done
```

Sous Windows, lancer la commande `jupyter nbconvert ...` une fois par notebook. Le notebook `04_amelioration` a
besoin de `data/raw` (pluie et limites) : lancer d'abord `python src/telecharger_donnees.py`. Le notebook
`05_atelier_transfert` (atelier de la séance 7, sans lien avec les prix) exige PyTorch, non installé par défaut :
`python -m pip install torch==2.15.0 --index-url https://download.pytorch.org/whl/cpu`, puis la même commande
avec `05`. Durées observées : `01` environ 10 s, `02` environ 40 s, `03` environ 5 s, `04` environ 50 s. Les
notebooks régénèrent les figures de `reports/figures/` (identiques octet pour octet), le `01` les données
préparées et le `04` `reports/amelioration/tableau_comparatif_j6.csv` (seules les colonnes de temps de calcul changent).

## 5. Figures et résultats

Les figures des rapports sont dans `reports/figures/` :

| Figures | Produites par |
|---|---|
| `fig1_evolution_prix.png`, `fig2_saisonnalite.png`, `fig3_cible_h3.png`, `fig4_dori_valeurs_figees.png` | notebook `01_exploration` (J3) |
| `j4_mae_par_pli.png` | notebook `02_modelisation` (J4) |
| `j5_erreurs_par_mois.png`, `j5_erreurs_par_region.png`, `j5_exemple_ouagadougou_mil.png` | notebook `03_evaluation` (J5), à partir des résultats versionnés du test |
| `j6_mae_par_pli.png`, `j6_test_par_mois.png` | notebook `04_amelioration` (J6) |
| `j7_tableau_de_bord.png`, `j7_detail_serie.png` | captures d'écran du tableau de bord (J7), non produites par un script |
| `rf_importance_permutation.png`, `rf_mae_par_region.png` | `src/bilan_final.py` (rapport final), à ne pas relancer |

Chiffres annoncés et fichiers qui les contiennent :

| Chiffre | Fichier (clé) | Reproductible |
|---|---|---|
| Validation J4 : naïve 26,39, naïve corrigée 24,09, Random Forest résiduel réglé 24,52 FCFA/kg | `reports/modelisation/resultats_validation.json`, `reports/journal_experiences.csv` | oui, `src/entrainement.py` |
| Validation J6 : modèle retenu 23,68 contre 24,09 pour la naïve corrigée, 6 plis sur 7 ; valeurs par pli | `reports/amelioration/resultats_j6.json` (`choix`, `combinaisons`, `references`) | oui, `src/amelioration.py` |
| Test J5 : 22,39 contre 22,91 | `reports/evaluation/resultats_test.json` (`test_h3.metriques`) | non (test déjà utilisé) |
| Test J6 : 21,67 (21,7), naïve corrigée 22,91 (22,9), naïve 24,43 (24,4) ; gain 1,24 [0,42 ; 2,13] ; h = 4 : 26,75 | `reports/amelioration/resultats_test_j6.json` (`test_h3.metriques`, `test_h3.gain_sur_naive_corrigee_saison`, `test_h4`) | non (test déjà utilisé) |
| Lot final : 43,22 contre 42,81 (naïve corrigée) et 39,17 (naïve) | `reports/bilan_final/bilan_final.json` (`lot_final`) | non (lu une seule fois) |
| Seuils d'alerte, intervalle à 80 %, résumé de l'évaluation | `modeles/fiche_modele.json`, `docs/fiche_modele.md` | oui, `src/entrainer.py` |
| 40 marchés retenus, 575 valeurs figées neutralisées | `data/processed/marches_retenus.csv`, `reports/journal_nettoyage.csv` | oui, `src/nettoyage.py` |

## 6. Limites

- 40 marchés seulement ; la région du Sahel n'est pas couverte (Dori écarté pour prix figés) ; les zones
  d'insécurité sont sous-représentées.
- Découpage administratif : les données du PAM utilisent les 13 anciennes régions ; le Burkina Faso compte 17 régions depuis le Conseil des ministres du 2 juillet 2025, et la correspondance des marchés avec les nouvelles régions reste à établir.
- Intervalle à 80 % large (environ 80 FCFA/kg) ; baisses de récolte précoces et chocs mal anticipés.
- Les alertes repèrent environ la moitié des fortes hausses avec une alerte juste sur dix : elles aident à trier,
  elles ne remplacent pas l'analyste.
- Diffusion réservée aux acteurs humanitaires (tableau de bord protégé par mot de passe).
- Surveillance et réentraînement : `docs/surveillance.md`.

## Plateforme web (lot 1)

Au-delà du prototype J7, une plateforme web (API FastAPI, base PostgreSQL, site Next.js, le tout sous Docker) se trouve dans `plateforme/`. Son lancement, son architecture, ses tests et ses limites sont décrits dans [`plateforme/README.md`](plateforme/README.md). Démonstration locale seulement.

## Données

PAM, « Burkina Faso - Food Prices » (HDX, CC BY-IGO) ; CHIRPS, « Burkina Faso: Rainfall Indicators at Subnational
Level » (HDX, CC BY) ; limites administratives COD-AB (OCHA, HDX, CC BY-IGO ; copie du J6 dans `data/reference/limites/`). Détail et
empreintes : `data/raw/README.md` et `data/reference/limites/README.md`.
Code de l'équipe sous licence MIT (fichier `LICENSE`) ; les données gardent la licence de leur source.

## Structure

```
app/               tableau de bord Streamlit (J7)
data/raw/          données brutes, jamais modifiées (non versionnées, voir le script de téléchargement)
data/processed/    données préparées (seules celles dont le prototype a besoin sont versionnées)
data/reference/    copie versionnée des limites des provinces utilisées au J6 (empreinte vérifiée)
docs/              cadrage (J1), plan (J2), journal de bord, retours, surveillance, fiche du modèle, script vidéo
modeles/           modèles livrés et fiche du modèle (J7)
notebooks/         01_exploration (J3), 02_modelisation (J4), 03_evaluation (J5), 04_amelioration et 05_atelier_transfert (J6)
reports/           rapports des jalons, figures, journaux de nettoyage et d'expériences, résultats
src/               code (variables, entraînement, évaluation, amélioration, prédiction, API)
tests/             tests du prototype (pytest)
```

## Équipe

| Membre | Rôle principal | Suppléance |
|---|---|---|
| Abdoul Aziz ZOROM | Chef de projet, responsable intégration (dépôt, tableau de bord) | Hassane MAHAMAT |
| Salifou KINDO | Responsable données, référent qualité et éthique | Abdoul Aziz ZOROM |
| Hassane MAHAMAT | Responsable modélisation | Salifou KINDO |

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

Prévisions enregistrées avant la publication des prix de novembre 2026 à janvier 2027 (l'historique Git en fait
foi) : naïves le 24/11/2026 (`reports/previsions_prospectives/previsions_h3_2026-11_a_2027-01.csv`), modèle du J5 et
naïve corrigée le 03/12/2026 (`previsions_modele_h3_2026-11_a_2027-01.csv`).
