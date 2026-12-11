# SahelPredict : application web (Next.js)

Interface de la plateforme (Next.js 16, Tailwind v4, shadcn/ui, next-themes). Elle appelle l'API FastAPI de `plateforme/api` :
les requêtes du navigateur passent par le relais `/api/:chemin*` de `next.config.ts` (variable `SAHELPREDICT_API_INTERNE`,
par défaut `http://localhost:8000`), et les composants serveur appellent l'API directement par `apiServeur()`.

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
