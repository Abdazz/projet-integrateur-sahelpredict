import { execFileSync } from "node:child_process";
import { closeSync, existsSync, mkdirSync, openSync, readFileSync, rmSync, statSync } from "node:fs";
import os from "node:os";
import path from "node:path";
import { expect, test, type Browser } from "@playwright/test";
import { DOSSIER_TMP, ETAT_SESSION, ETAT_SESSION_ADMIN, ORIGINE, dansService, sql } from "./aides";

// Publication mensuelle de bout en bout, à travers l'interface d'administration : fichier fabriqué (un mois de plus
// que les données réelles) déposé, étapes suivies jusqu'à la relecture, brouillon invisible des analystes, puis
// publication et effets visibles par un analyste ; une seconde préparation sans mois nouveau est bloquée.
//
// Ce test écrit dans la base de démonstration (prix synthétiques de novembre 2026, publication) : la base est
// sauvegardée avant (pg_dump) et restaurée après (pg_restore), puis l'on contrôle que les réunions servies sont
// identiques et qu'aucun prix de 2026-11 ne reste (P10). En cas d'échec de la restauration, la sauvegarde est
// conservée dans e2e/.tmp/ (jamais versionné) pour une restauration à la main.
test.describe.configure({ mode: "serial" });
test.setTimeout(300_000);

const SAUVEGARDE = path.join(DOSSIER_TMP, "sauvegarde.dump");
const FICHIER = path.join(DOSSIER_TMP, "pam_fabrique.csv");
const API = path.resolve(__dirname, "../../api");
const PYTHON = process.env.SAHELPREDICT_PYTHON ?? path.join(os.homedir(), ".venvs/sahelpredict-plateforme/bin/python");
const MOIS_NOUVEAU = "2026-11";
const REUNION = "2027-01";

let reunionsAvant = "";
let dernierTravailAvant = 0;
/** Vrai seulement si CETTE exécution a écrit la sauvegarde : jamais de restauration d'une sauvegarde plus ancienne. */
let sauvegardeFaite = false;

async function lireReunions(browser: Browser): Promise<string> {
  const contexte = await browser.newContext({ storageState: ETAT_SESSION });
  const r = await contexte.request.get(`${ORIGINE}/api/v1/reunions`);
  expect(r.ok(), `réunions : statut ${r.status()}`).toBeTruthy();
  const texte = await r.text();
  await contexte.close();
  return texte;
}

test.beforeAll(async ({ browser }) => {
  mkdirSync(DOSSIER_TMP, { recursive: true });
  if (existsSync(SAUVEGARDE)) {
    throw new Error(
      `Une sauvegarde précédente n'a pas été restaurée (${SAUVEGARDE}) : restaurer d'abord à la main, voir le README ` +
        "(section « Test de bout en bout qui publie »), puis supprimer ce fichier.",
    );
  }
  // Une exécution précédente interrompue aurait laissé des prix synthétiques : on refuse de sauvegarder cet état.
  expect(sql(`SELECT count(*) FROM prix WHERE mois = '${MOIS_NOUVEAU}'`), "base de démonstration déjà modifiée : restaurer d'abord").toBe("0");
  expect(sql("SELECT count(*) FROM publications WHERE statut = 'brouillon'"), "un brouillon attend déjà sa relecture").toBe("0");

  const fd = openSync(SAUVEGARDE, "w");
  try {
    dansService("db", ["pg_dump", "-U", "sahelpredict", "-Fc", "sahelpredict"], { sortie: fd });
  } finally {
    closeSync(fd);
  }
  expect(statSync(SAUVEGARDE).size, "sauvegarde vide").toBeGreaterThan(10_000);
  sauvegardeFaite = true;
  reunionsAvant = await lireReunions(browser);
  dernierTravailAvant = Number(sql("SELECT coalesce(max(id), 0) FROM travaux"));

  // Fichier au format du PAM : données réelles plus un mois fabriqué (aucun accès au réseau).
  const sortie = openSync(FICHIER, "w");
  try {
    execFileSync(PYTHON, ["-m", "tests.fabrique_pam", "--mois-en-plus", "1"], { cwd: API, stdio: ["ignore", sortie, "pipe"] });
  } finally {
    closeSync(sortie);
  }
  expect(statSync(FICHIER).size).toBeGreaterThan(100_000);
});

test.afterAll(async ({ browser }) => {
  // Seule la sauvegarde écrite par cette exécution est restaurée (une plus ancienne n'est jamais touchée).
  if (!sauvegardeFaite) return;
  // Dossiers de travail des préparations de ce test (le volume n'est pas couvert par la sauvegarde de la base).
  const nouveaux = sql(`SELECT id FROM travaux WHERE id > ${dernierTravailAvant}`).split("\n").filter(Boolean);
  dansService("db", ["pg_restore", "--clean", "--if-exists", "-U", "sahelpredict", "-d", "sahelpredict"], {
    entree: readFileSync(SAUVEGARDE),
  });
  for (const id of nouveaux) {
    if (/^\d+$/.test(id)) dansService("api", ["rm", "-rf", `/app/plateforme/donnees/travail/${id}`]);
  }
  expect(sql(`SELECT count(*) FROM prix WHERE mois = '${MOIS_NOUVEAU}'`)).toBe("0");
  expect(await lireReunions(browser), "réunions identiques avant et après le test").toBe(reunionsAvant);
  rmSync(SAUVEGARDE);
  rmSync(FICHIER, { force: true });
});

test("préparation par dépôt de fichier, relecture, brouillon invisible, publication", async ({ browser }) => {
  const admin = await browser.newContext({ storageState: ETAT_SESSION_ADMIN });
  const analyste = await browser.newContext({ storageState: ETAT_SESSION });
  const page = await admin.newPage();

  // Dépôt du fichier et suivi des étapes jusqu'à la relecture.
  await page.goto("/admin/publications");
  await expect(page.getByRole("heading", { level: 1, name: "Publications" })).toBeVisible();
  await page.getByRole("button", { name: "Préparer une publication" }).click();
  await page.getByLabel(/^Fichier du PAM/).setInputFiles(FICHIER);
  await page.getByRole("button", { name: "Lancer la préparation" }).click();
  const etapes = page.getByRole("list", { name: "Étapes de la préparation" });
  await expect(etapes).toBeVisible();
  await expect(etapes.getByText("Relecture par l'administrateur")).toBeVisible();
  const relire = page.getByRole("link", { name: "Relire la publication" });
  await expect(relire).toBeVisible({ timeout: 240_000 });
  await expect(etapes.locator("li").filter({ hasText: "Relecture par l'administrateur" })).toContainText("En cours");
  await relire.click();

  // Relecture : rapport de qualité et aperçu des 120 prévisions (40 marchés, 3 céréales).
  await expect(page).toHaveURL(/\/admin\/publications\/\d+$/);
  await expect(page.getByRole("heading", { level: 2, name: "Rapport de qualité" })).toBeVisible();
  await expect(page.getByRole("heading", { level: 2, name: "Aperçu des prévisions" })).toBeVisible();
  await expect(page.getByText("120 prévisions affichées sur 120")).toBeVisible();

  // Le brouillon n'est visible d'aucun analyste : la liste des réunions est inchangée et la réunion de janvier 2027
  // garde l'origine publiée (2026-10).
  expect(await lireReunions(browser), "réunions inchangées tant que le brouillon n'est pas publié").toBe(reunionsAvant);
  const avant = await analyste.request.get(`${ORIGINE}/api/v1/reunions/${REUNION}`);
  if (avant.status() !== 404) {
    expect(avant.ok()).toBeTruthy();
    expect(((await avant.json()) as { mois_origine: string | null }).mois_origine).toBe("2026-10");
  }

  // Décision : case de prise de connaissance si des contrôles sont à examiner, « Publier », confirmation.
  const priseDeConnaissance = page.getByRole("checkbox", { name: "J'ai pris connaissance des contrôles à examiner" });
  if ((await priseDeConnaissance.count()) > 0) await priseDeConnaissance.check();
  await page.getByRole("button", { name: "Publier", exact: true }).click();
  await page.getByRole("dialog").getByRole("button", { name: "Confirmer la publication" }).click();
  await expect(page.getByRole("status").filter({ hasText: /publiée/ })).toBeVisible({ timeout: 60_000 });

  // L'analyste voit la nouvelle origine et le premier mois de suivi.
  const vue = await analyste.newPage();
  await vue.goto(`/?reunion=${REUNION}`);
  await expect(vue.getByText(/Derniers prix publiés à la date de la publication\s*:\s*novembre 2026/)).toBeVisible();
  await vue.goto("/suivi");
  await expect(vue.getByRole("heading", { level: 1, name: "Suivi des prévisions" })).toBeVisible();
  await expect(vue.getByRole("table").first()).toContainText("novembre 2026");

  await admin.close();
  await analyste.close();
});

test("seconde préparation sans mois nouveau : contrôle « Nouveau mois de données » bloquant", async ({ browser }) => {
  const admin = await browser.newContext({ storageState: ETAT_SESSION_ADMIN });
  const page = await admin.newPage();
  await page.goto("/admin/publications");
  await page.getByRole("button", { name: "Préparer une publication" }).click();
  await page.getByLabel(/^Fichier du PAM/).setInputFiles(FICHIER);
  await page.getByRole("button", { name: "Lancer la préparation" }).click();
  const echec = page.getByRole("alert").filter({ hasText: "Échec de la préparation" });
  await expect(echec).toBeVisible({ timeout: 240_000 });
  await expect(echec).toContainText("Nouveau mois de données");
  await expect(page.getByRole("link", { name: "Relire la publication" })).toHaveCount(0);
  await admin.close();
});
