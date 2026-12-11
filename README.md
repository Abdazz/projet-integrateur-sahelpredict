# SahelPredict : prévision du prix des céréales au Burkina Faso

Projet intégrateur du Master 1 Intelligence Artificielle, Université Aube Nouvelle (U-AUBEN), Ouagadougou,
année 2025-2026. Enseignant : Dr NKUNA WA NKUNA Charles. Version 1.0 (jalon J7, 04/12/2026).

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

```
git clone https://github.com/Abdazz/projet-integrateur-sahelpredict.git
cd projet-integrateur-sahelpredict
python -m venv .venv
source .venv/bin/activate          # Windows : .venv\Scripts\activate
pip install -r requirements.txt
python -m pytest                   # 13 tests doivent passer (environ 15 s)
```

## 2. Utiliser le prototype

Les modèles (`modeles/`) et les données préparées (`data/processed/prix_cereales_mensuels.csv`) sont fournis.

```
export SAHELPREDICT_MOT_DE_PASSE="choisir-un-mot-de-passe"   # Windows : set SAHELPREDICT_MOT_DE_PASSE=...
export SAHELPREDICT_CLE_API="choisir-une-cle-longue"
streamlit run app/interface.py           # tableau de bord : http://localhost:8501
uvicorn src.api:app --port 8000          # API : http://localhost:8000/docs
```

Exemple d'appel de l'API :

```
curl -X POST http://localhost:8000/predire -H "Content-Type: application/json" -H "X-Cle-API: $SAHELPREDICT_CLE_API" \
     -d '{"marche": "Kaya", "cereale": "mil", "mois_reunion": "2026-12"}'
```

La réponse donne le mois cible, l'horizon, le dernier prix publié, la prévision, l'intervalle à 80 %, la variation
prévue, l'alerte et deux repères (naïve corrigée de la saisonnalité, naïve). Une demande invalide (marché non
couvert, céréale inconnue, mois mal écrit, données trop anciennes) renvoie le code 422 et un message. Diffusion réservée
aux acteurs humanitaires (décision du J2) : le tableau de bord demande un mot de passe et l'API une clé (en-tête
`X-Cle-API`) ; sans clé configurée sur le serveur, l'API refuse toute prévision (code 503).

Avec Docker : `docker build -t sahelpredict:1.0 .` puis `docker run -p 8000:8000 sahelpredict:1.0`
(tableau de bord : voir la fin du `Dockerfile`).

## 3. Reproduire le modèle

```
python src/entrainer.py                  # recrée modeles/modele_h3.joblib, modele_h4.joblib et fiche_modele.json (< 1 min)
python -m pytest
```

`src/entrainer.py` lit le choix du J6 (`reports/amelioration/`). Pour tout refaire depuis les données brutes :

```
python src/telecharger_donnees.py        # data/raw : prix PAM, pluie CHIRPS, limites administratives
python src/nettoyage.py                  # J3 : data/processed + reports/journal_nettoyage.csv
python src/entrainement.py               # J4 : validation croisée (environ 3 min)
python src/evaluation.py                 # J5 : évaluation sur le test (déjà faite le 29/11/2026 : ne pas relancer)
python src/amelioration.py               # J6 : variables, modèles, combinaisons, règle de décision (environ 3 min)
python src/evaluation_j6.py              # J6 : seconde utilisation déclarée du test (faite le 03/12/2026)
python src/entrainer.py                  # J7 : modèles livrés
```

Le PAM met ses données à jour chaque semaine : un nouveau téléchargement change l'empreinte des données, et le
test `test_fiche_et_empreintes` le signale tant que `src/entrainer.py` n'a pas été relancé. Les notebooks
`01` à `05` relisent les sorties de ces scripts (`jupyter nbconvert --to notebook --execute --inplace notebooks/0X_*.ipynb`).

## 4. Limites

- 40 marchés seulement ; la région du Sahel n'est pas couverte (Dori écarté pour prix figés) ; les zones
  d'insécurité sont sous-représentées.
- Intervalle à 80 % large (environ 80 FCFA/kg) ; baisses de récolte précoces et chocs mal anticipés.
- Les alertes repèrent environ la moitié des fortes hausses avec une alerte juste sur dix : elles aident à trier,
  elles ne remplacent pas l'analyste.
- Diffusion réservée aux acteurs humanitaires (tableau de bord protégé par mot de passe).
- Surveillance et réentraînement : `docs/surveillance.md`.

## Plateforme web (lot 1)

Au-delà du prototype J7, une plateforme web (API FastAPI, base PostgreSQL, site Next.js, le tout sous Docker) se trouve dans `plateforme/`. Son lancement, son architecture, ses tests et ses limites sont décrits dans [`plateforme/README.md`](plateforme/README.md). Démonstration locale seulement.

## Données

PAM, « Burkina Faso - Food Prices » (HDX, CC BY-IGO) ; CHIRPS, « Burkina Faso: Rainfall Indicators at Subnational
Level » (HDX, CC BY) ; limites administratives COD-AB (HDX, CC BY-IGO). Détail et empreintes : `data/raw/README.md`.

## Structure

```
app/               tableau de bord Streamlit (J7)
data/raw/          données brutes, jamais modifiées (non versionnées, voir le script de téléchargement)
data/processed/    données préparées (seules celles dont le prototype a besoin sont versionnées)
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
