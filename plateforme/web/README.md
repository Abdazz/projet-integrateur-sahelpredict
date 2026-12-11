# SahelPredict : application web (Next.js)

Interface de la plateforme (Next.js 16, Tailwind v4, shadcn/ui, next-themes). Elle appelle l'API FastAPI de `plateforme/api` :
en développement (`npm run dev`), les requêtes du navigateur passent par le relais `/api/:chemin*` de `next.config.ts`
(variable `SAHELPREDICT_API_INTERNE`, par défaut `http://localhost:8000`) ; dans la pile Docker, c'est Caddy qui envoie
`/api/*` directement à l'API (le relais Next n'est alors jamais atteint). Les composants serveur appellent l'API
directement par `apiServeur()` : une réponse 401 redirige vers `/connexion?suite=…`, et chaque `.catch` passe par
`siIndisponible`, qui relance les redirections de Next au lieu de les avaler.

## Commandes

| Commande | Rôle |
|---|---|
| `npm run dev` | serveur de développement sur http://localhost:3000 |
| `npm run test` | tests unitaires (Vitest, jsdom) |
| `npm run lint` / `npm run typecheck` | ESLint / TypeScript |
| `npm run build` | construction de production (sortie `standalone`) |
| `npm run api:types` | régénère `src/lib/api/types.ts` à partir de `../api/openapi.json` |
| `npm run e2e` | tests de bout en bout (Playwright) |

Variables : `SAHELPREDICT_API_INTERNE` (adresse de l'API), `SAHELPREDICT_ORIGINE_WEB` (en-tête `Origin` envoyé par les appels
serveur qui modifient l'état, par défaut `http://localhost:3000`).

## Carte des marchés : contour et worker copiés avant `dev` et `build`

La carte (MapLibre) n'utilise aucune tuile externe. Le contour du Burkina a une source unique,
`plateforme/donnees/burkina.geojson` (produit par `python -m taches.preparer_carte` depuis `plateforme/`, versionné, copié aussi
dans l'image de l'API pour la note PDF). Les scripts npm `predev` et `prebuild` lancent `scripts/copier-contour.mjs`, qui copie
ce contour et le worker de MapLibre dans `public/carte/` (copies réelles, pas de lien symbolique : exFAT). Ces copies sont
ignorées par Git ; `npm run test` n'en dépend pas. Tout autre lancement du serveur (Playwright `webServer`, Docker) doit appeler
`node scripts/copier-contour.mjs` avant `next dev`, `next build` ou `next start` : sans le worker, la carte est indisponible
et la liste des marchés la remplace. Il n'existe pas encore de configuration Playwright : à brancher à la tâche 19.

## Installation sur un disque exFAT (liens symboliques interdits)

Le dépôt se trouve sur un disque exFAT, qui refuse les liens symboliques ; l'installation par défaut de npm échoue
(`EPERM: symlink`) en créant `node_modules/.bin`. Le fichier `.npmrc` contient donc `bin-links=false`, et chaque script
`package.json` appelle les outils directement par `node node_modules/<paquet>/...` au lieu de `node_modules/.bin`.
Pour un outil sans script (par exemple shadcn) : `node node_modules/shadcn/dist/index.js <commande>`.
Sur un système de fichiers ordinaire, ces contournements restent sans effet.

## Production (sortie standalone)

`npm run start` lance `node .next/standalone/server.js`. Le dossier `standalone` ne contient ni `public/` ni `.next/static` :
ils doivent être copiés à côté (`public/` dans `.next/standalone/public`, `.next/static` dans `.next/standalone/.next/static`).
La tâche Docker s'en charge ; sans cette copie, logos, polices et scripts ne sont pas servis.

## Police

Noto Sans (Regular et Bold, licence SIL OFL 1.1, `src/fonts/OFL.txt`) est chargée par `next/font/local` : la construction n'a besoin
d'aucun accès réseau.
