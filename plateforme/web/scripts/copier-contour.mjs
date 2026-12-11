// Copie le contour simplifié du Burkina (source unique : plateforme/donnees/burkina.geojson) dans public/carte/.
// Copie aussi le worker de MapLibre (chargé par adresse : le bundleur ne sait pas le localiser).
// Copie réelle (pas de lien symbolique : disque exFAT). Lancé avant `dev` et `build`.
import { copyFileSync, existsSync, mkdirSync } from "node:fs";
import { dirname, resolve } from "node:path";
import { fileURLToPath } from "node:url";

const ici = dirname(fileURLToPath(import.meta.url));
const source = resolve(ici, "../../donnees/burkina.geojson");
const cible = resolve(ici, "../public/carte/burkina.geojson");

if (!existsSync(source)) {
  console.warn(`Contour absent (${source}) : lancer « python -m taches.preparer_carte » depuis plateforme/. La carte s'affichera sans contour.`);
} else {
  mkdirSync(dirname(cible), { recursive: true });
  copyFileSync(source, cible);
}

// Worker de MapLibre : servi par le site lui-même (aucun CDN), mis en cache par le navigateur.
const worker = resolve(ici, "../node_modules/maplibre-gl/dist/maplibre-gl-worker.mjs");
if (existsSync(worker)) {
  mkdirSync(dirname(cible), { recursive: true });
  copyFileSync(worker, resolve(dirname(cible), "maplibre-gl-worker.mjs"));
} else {
  console.warn("Worker MapLibre introuvable : npm install requis.");
}
