import { defineConfig, devices } from "@playwright/test";

/**
 * Tests de bout en bout : la pile Docker complète doit tourner
 * (`docker compose -f plateforme/docker-compose.yml up -d --build`).
 * Un seul worker : les tests partagent le compte e2e@sahelpredict.local et sa sélection.
 */
export default defineConfig({
  testDir: "./e2e",
  globalSetup: "./e2e/preparation.ts",
  // Sessions des comptes de test fermées, administrateur e2e désactivé, fichiers de session supprimés.
  globalTeardown: "./e2e/nettoyage.ts",
  fullyParallel: false,
  workers: 1,
  retries: 0,
  timeout: 60_000,
  expect: { timeout: 10_000 },
  reporter: [["list"], ["html", { open: "never" }]],
  use: {
    baseURL: process.env.SAHELPREDICT_E2E_URL ?? "http://localhost:3000",
    locale: "fr-FR",
    trace: "retain-on-failure",
  },
  projects: [{ name: "chromium", use: { ...devices["Desktop Chrome"] } }],
});
