import { execFileSync } from "node:child_process";
import { closeSync, existsSync, mkdirSync, openSync, readdirSync, readFileSync, statSync } from "node:fs";
import os from "node:os";
import path from "node:path";
import { expect, type Browser, type Page } from "@playwright/test";
import { DOSSIER_TMP, ETAT_SESSION, ORIGINE, dansService, sql } from "./aides";

// Outils communs des tests qui publient (publication.spec.ts, notifications.spec.ts) : ces tests écrivent dans la
// base de démonstration (prix synthétiques de novembre 2026, publication, courriels) ; la base est sauvegardée avant
// (pg_dump) et restaurée après (pg_restore), puis l'on contrôle que les réunions servies sont identiques et qu'aucun
// prix de 2026-11 ne reste (P10). En cas d'échec de la restauration, la sauvegarde est conservée dans e2e/.tmp/
// (jamais versionné) pour une restauration à la main.

const API = path.resolve(__dirname, "../../api");
const PYTHON = process.env.SAHELPREDICT_PYTHON ?? path.join(os.homedir(), ".venvs/sahelpredict-plateforme/bin/python");
/** Mois fabriqué (un mois de plus que les données réelles) et réunion servie par sa publication (origine + 2). */
export const MOIS_NOUVEAU = "2026-11";
export const REUNION = "2027-01";

/** Réunions publiées vues par l'analyste e2e (texte brut de la réponse, comparé avant et après). */
export async function lireReunions(browser: Browser): Promise<string> {
  const contexte = await browser.newContext({ storageState: ETAT_SESSION });
  const r = await contexte.request.get(`${ORIGINE}/api/v1/reunions`);
  expect(r.ok(), `réunions : statut ${r.status()}`).toBeTruthy();
  const texte = await r.text();
  await contexte.close();
  return texte;
}

/**
 * Refuse de commencer si une sauvegarde d'une exécution précédente est restée (restauration manquée) ou si la base
 * porte déjà des traces d'une publication de test : on ne sauvegarde jamais cet état.
 */
export function verifierBaseIntacte(): void {
  mkdirSync(DOSSIER_TMP, { recursive: true });
  const restes = readdirSync(DOSSIER_TMP).filter((f) => f.endsWith(".dump"));
  if (restes.length > 0) {
    throw new Error(
      `Une sauvegarde précédente n'a pas été restaurée (${restes.map((f) => path.join(DOSSIER_TMP, f)).join(", ")}) : ` +
        "restaurer d'abord à la main, voir le README (section « Test de bout en bout qui publie »), puis supprimer ce fichier.",
    );
  }
  expect(sql(`SELECT count(*) FROM prix WHERE mois = '${MOIS_NOUVEAU}'`), "base de démonstration déjà modifiée : restaurer d'abord").toBe("0");
  expect(sql("SELECT count(*) FROM publications WHERE statut = 'brouillon'"), "un brouillon attend déjà sa relecture").toBe("0");
}

/** Sauvegarde complète de la base de démonstration (format personnalisé de pg_dump). */
export function sauvegarderBase(fichier: string): void {
  if (existsSync(fichier)) throw new Error(`Sauvegarde déjà présente : ${fichier}`);
  const fd = openSync(fichier, "w");
  try {
    dansService("db", ["pg_dump", "-U", "sahelpredict", "-Fc", "sahelpredict"], { sortie: fd });
  } finally {
    closeSync(fd);
  }
  expect(statSync(fichier).size, "sauvegarde vide").toBeGreaterThan(10_000);
}

/** Dernier dossier de travail des préparations (le volume n'est pas couvert par la sauvegarde de la base). */
export function dernierTravail(): number {
  return Number(sql("SELECT coalesce(max(id), 0) FROM travaux"));
}

/**
 * Restaure la base depuis `fichier` et supprime les dossiers de travail créés depuis `dernierTravailAvant`.
 * Le fichier n'est pas supprimé ici : l'appelant le supprime après ses propres contrôles d'égalité.
 */
export function restaurerBase(fichier: string, dernierTravailAvant: number): void {
  const nouveaux = sql(`SELECT id FROM travaux WHERE id > ${dernierTravailAvant}`).split("\n").filter(Boolean);
  dansService("db", ["pg_restore", "--clean", "--if-exists", "-U", "sahelpredict", "-d", "sahelpredict"], {
    entree: readFileSync(fichier),
  });
  for (const id of nouveaux) {
    if (/^\d+$/.test(id)) dansService("api", ["rm", "-rf", `/app/plateforme/donnees/travail/${id}`]);
  }
}

/** Fichier au format du PAM : données réelles plus un mois fabriqué (aucun accès au réseau). */
export function fabriquerFichier(fichier: string): void {
  const sortie = openSync(fichier, "w");
  try {
    execFileSync(PYTHON, ["-m", "tests.fabrique_pam", "--mois-en-plus", "1"], { cwd: API, stdio: ["ignore", sortie, "pipe"] });
  } finally {
    closeSync(sortie);
  }
  expect(statSync(fichier).size).toBeGreaterThan(100_000);
}

/** Dépose `fichier` dans l'espace d'administration et suit les étapes jusqu'au lien « Relire la publication ». */
export async function preparerJusquALaRelecture(page: Page, fichier: string): Promise<void> {
  await page.goto("/admin/publications");
  await expect(page.getByRole("heading", { level: 1, name: "Publications" })).toBeVisible();
  await page.getByRole("button", { name: "Préparer une publication" }).click();
  await page.getByLabel(/^Fichier du PAM/).setInputFiles(fichier);
  await page.getByRole("button", { name: "Lancer la préparation" }).click();
  const etapes = page.getByRole("list", { name: "Étapes de la préparation" });
  await expect(etapes).toBeVisible();
  await expect(etapes.getByText("Relecture par l'administrateur")).toBeVisible();
  const relire = page.getByRole("link", { name: "Relire la publication" });
  await expect(relire).toBeVisible({ timeout: 240_000 });
  await expect(etapes.locator("li").filter({ hasText: "Relecture par l'administrateur" })).toContainText("En cours");
  await relire.click();
  await expect(page).toHaveURL(/\/admin\/publications\/\d+$/);
}

/** Sur la page de relecture : prise de connaissance des contrôles s'il y en a, « Publier », confirmation. */
export async function publierLeBrouillon(page: Page): Promise<void> {
  const priseDeConnaissance = page.getByRole("checkbox", { name: "J'ai pris connaissance des contrôles à examiner" });
  if ((await priseDeConnaissance.count()) > 0) await priseDeConnaissance.check();
  await page.getByRole("button", { name: "Publier", exact: true }).click();
  await page.getByRole("dialog").getByRole("button", { name: "Confirmer la publication" }).click();
  await expect(page.getByRole("status").filter({ hasText: /publiée/ })).toBeVisible({ timeout: 60_000 });
}
