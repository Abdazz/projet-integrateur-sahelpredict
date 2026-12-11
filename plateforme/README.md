# SahelPredict : plateforme web (lot 1)

Plateforme de consultation des prévisions à un horizon de 3 à 4 mois du prix de détail du mil, du sorgho et du maïs sur 40 marchés du Burkina Faso, destinée aux analystes de la sécurité alimentaire qui préparent la réunion de programmation du mois. Le lot 1 reprend le modèle du prototype J7 (Random Forest, Gradient Boosting et naïve corrigée de la saisonnalité) derrière une API, une base de données et un site web. Démonstration locale seulement.

## Lancer la pile

Prérequis : Docker avec Compose. Depuis la racine du dépôt :

```bash
SAHELPREDICT_COMMIT=$(git rev-parse --short HEAD) docker compose -f plateforme/docker-compose.yml up -d --build
docker compose -f plateforme/docker-compose.yml exec -T api python -m taches.initialiser
docker compose -f plateforme/docker-compose.yml exec api python -m taches.comptes creer prenom.nom@exemple.org \
  --nom "Prénom Nom" --organisation "Organisation" --fonction "Analyste"
```

Le mot de passe est demandé en saisie masquée (12 caractères au moins). Ouvrir ensuite http://localhost:3000 et se connecter. Les courriels envoyés par la plateforme (demandes d'accès, réinitialisation) ne partent pas : ils sont capturés par Mailpit, consultable sur http://localhost:8025.

| Service | Adresse locale | Rôle |
|---|---|---|
| `web` | http://localhost:3000 | site Next.js (construction `standalone`, Node 24) |
| `api` | http://127.0.0.1:8000 | API FastAPI (documentation sur `/docs`) |
| `db` | localhost:5434 | PostgreSQL 17 (le port 5433 est laissé libre pour d'autres projets) |
| `mailpit` | http://localhost:8025 | boîte de réception de développement (SMTP sur le port 1025) |

La variable `SAHELPREDICT_COMMIT` n'est lue qu'à la construction de l'image de l'API : Git est absent de l'image, et le commit enregistré avec chaque publication calculée provient de cet argument (valeur « inconnu » si elle est omise). Les identifiants de la base et de Mailpit dans `docker-compose.yml` sont des identifiants de développement, à remplacer avant toute mise en ligne.

Gestion des comptes (depuis le conteneur de l'API) : `python -m taches.comptes lister|valider|refuser|desactiver|creer`. Une demande d'accès faite sur le site reste « en attente » jusqu'à `valider`, qui envoie à l'intéressé un lien de 72 heures pour choisir son mot de passe.

## Architecture

- `plateforme/api` : FastAPI, SQLAlchemy 2, Alembic, sessions par cookie `HttpOnly` (Argon2id), limitation des tentatives, contrôle de l'en-tête `Origin`, exports PDF (WeasyPrint) et Excel. Les prévisions sont calculées par `src/predire.py` du prototype, sans en modifier la logique.
- `plateforme/taches` : initialisation idempotente de la base (migrations, 40 marchés, prix, archives de prévisions, publication calculée), gestion des comptes, calibration de la règle de référence.
- `plateforme/web` : Next.js 16 (composants serveur, relais `/api/*` vers l'API), Tailwind v4, carte MapLibre chargée à la demande, polices locales (aucun appel à un service tiers), modes clair et sombre.
- `plateforme/donnees` : contour simplifié du Burkina et calibration de la règle de référence.

Les images de l'API et du site se construisent depuis la racine du dépôt avec leur propre `Dockerfile.dockerignore` (tout est exclu, puis seul le nécessaire est rouvert).

## Tests

| Niveau | Commande | Résultat au 11/12/2026 |
|---|---|---|
| API (pytest, base PostgreSQL de test sur le port 5434) | `cd plateforme/api && pytest` | 177 réussis |
| Site (Vitest) | `cd plateforme/web && npm run test` | 225 réussis (24 fichiers) |
| Site (ESLint, TypeScript, construction) | `npm run lint`, `npm run typecheck`, `npm run build` | sans erreur |
| Prototype J7 (racine) | `python -m pytest tests` | 13 réussis |
| Bout en bout (Playwright, pile Docker lancée) | `cd plateforme/web && npm run e2e` | 23 réussis, deux exécutions consécutives |

Les tests de bout en bout (`plateforme/web/e2e`) couvrent le parcours de l'analyste (connexion, accueil, carte, fiche de Boromo, sélection avec note, note PDF, thème, déconnexion), l'accessibilité (axe-core, WCAG 2.2 A et AA, 9 pages en mode clair et en mode sombre, aucune exclusion nécessaire), l'absence de débordement horizontal à 360 × 740 et l'affichage du bandeau de fiabilité en moins de 3 secondes avec un réseau limité à 1,6 Mbit/s en réception, 750 kbit/s en émission et 300 ms de latence (environ 1,1 s mesuré). La préparation globale initialise la base, crée ou remet à zéro le compte `e2e@sahelpredict.local` et ouvre une session. Le mot de passe vient de `SAHELPREDICT_E2E_MDP` ; s'il est absent, un mot de passe aléatoire est tiré à chaque exécution (jamais affiché ni enregistré). La sélection du compte est vidée avant et après le parcours.

### Lighthouse (mobile, accueil, session ouverte)

```bash
curl -s -c cookies.txt -H "Origin: http://localhost:3000" -H "Content-Type: application/json" \
  -d '{"courriel": "...", "mot_de_passe": "..."}' http://localhost:3000/api/v1/auth/connexion
# entetes.json : {"Cookie": "sp_session=<valeur du cookie>"}  (fichier à ne pas versionner)
CHROME_PATH=<chromium de Playwright> npx lighthouse http://localhost:3000/ \
  --only-categories=performance,accessibility --extra-headers=entetes.json --output=json
```

| Mesure (trois exécutions) | Performance | Accessibilité |
|---|---|---|
| Score | 100, 100, 99 | 100, 100, 100 |

Cibles : performance d'au moins 90, accessibilité d'au moins 95. Rendu le plus lent : FCP et LCP de 0,8 s, TBT de 90 ms, CLS de 0. Mesures faites sur une machine de développement avec l'émulation mobile et le ralentissement simulé par défaut de Lighthouse ; elles varient d'une exécution à l'autre.

## Limites connues

- Démonstration locale seulement : aucun hébergement, aucun envoi de courriel réel. Avant toute ouverture réelle, la formalité légale auprès de l'ARCOD (protection des données personnelles collectées par les demandes d'accès) reste à accomplir, et les identifiants de développement sont à remplacer.
- Le découpage géographique reprend les 13 anciennes régions du fichier de prix (pas les 17 régions actuelles) ; la région du Sahel n'est pas couverte (prix figés à Dori).
- Le mode « règle de référence » (affiché lorsque le modèle ne bat pas la référence en suivi réel) n'a jamais été observé en situation réelle : il est couvert par des tests, pas par des données vécues. Le suivi de la fiabilité en est à ses débuts (état « fiabilité récente en cours de mesure »).
- Les prévisions reposent sur des prix publiés avec trois à quatre mois de retard : à partir de cinq mois, la plateforme affiche « données trop anciennes » et aucune prévision.
- Source des données : PAM, Burkina Faso - Food Prices (HDX), licence CC BY-IGO.
