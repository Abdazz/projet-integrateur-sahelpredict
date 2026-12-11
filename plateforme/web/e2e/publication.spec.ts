import { rmSync } from "node:fs";
import path from "node:path";
import { expect, test } from "@playwright/test";
import { DOSSIER_TMP, ETAT_SESSION, ETAT_SESSION_ADMIN, ORIGINE, sql } from "./aides";
import {
  MOIS_NOUVEAU,
  REUNION,
  attendreFinDesEnvois,
  compterTablesControlees,
  dernierTravail,
  fabriquerFichier,
  lireReunions,
  preparerJusquALaRelecture,
  publierLeBrouillon,
  restaurerBase,
  sauvegarderBase,
  verifierBaseIntacte,
} from "./publication-commune";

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

let reunionsAvant = "";
let dernierTravailAvant = 0;
/** Lignes du journal d'audit, des publications et des comptes à l'instant de la sauvegarde. */
let tablesAvant: Record<string, string> = {};
/** Vrai seulement si CETTE exécution a écrit la sauvegarde : jamais de restauration d'une sauvegarde plus ancienne. */
let sauvegardeFaite = false;

test.beforeAll(async ({ browser }) => {
  // Refus si une sauvegarde est restée ou si la base porte déjà des prix de 2026-11 ou un brouillon.
  verifierBaseIntacte();
  sauvegarderBase(SAUVEGARDE);
  sauvegardeFaite = true;
  tablesAvant = compterTablesControlees();
  reunionsAvant = await lireReunions(browser);
  dernierTravailAvant = dernierTravail();
  fabriquerFichier(FICHIER);
});

test.afterAll(async ({ browser }) => {
  // Seule la sauvegarde écrite par cette exécution est restaurée (une plus ancienne n'est jamais touchée).
  if (!sauvegardeFaite) return;
  await attendreFinDesEnvois();
  restaurerBase(SAUVEGARDE, dernierTravailAvant);
  expect(compterTablesControlees(), "journal d'audit, publications et comptes identiques").toEqual(tablesAvant);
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
  await preparerJusquALaRelecture(page, FICHIER);

  // Relecture : rapport de qualité et aperçu des 120 prévisions (40 marchés, 3 céréales).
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
  await publierLeBrouillon(page);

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
