import { expect, test } from "@playwright/test";
import { ETAT_SESSION, ETAT_SESSION_ADMIN, ID_BOROMO } from "./aides";

test.use({ storageState: ETAT_SESSION });

test.describe("mobile 360 × 740", () => {
  // Un contexte par page : session de l'analyste, ou de l'administrateur pour l'espace d'administration.
  const PAGES = [
    { chemin: "/", etat: ETAT_SESSION },
    { chemin: "/marches", etat: ETAT_SESSION },
    { chemin: `/marches/${ID_BOROMO}`, etat: ETAT_SESSION },
    { chemin: "/suivi", etat: ETAT_SESSION },
    { chemin: "/admin", etat: ETAT_SESSION_ADMIN },
    { chemin: "/admin/comptes", etat: ETAT_SESSION_ADMIN },
    { chemin: "/admin/publications", etat: ETAT_SESSION_ADMIN },
    { chemin: "/admin/surveillance", etat: ETAT_SESSION_ADMIN },
    { chemin: "/admin/journal", etat: ETAT_SESSION_ADMIN },
  ];

  for (const { chemin, etat } of PAGES) {
    test(`${chemin} ne déborde pas horizontalement`, async ({ browser }) => {
      const contexte = await browser.newContext({
        storageState: etat,
        viewport: { width: 360, height: 740 },
        isMobile: true,
        hasTouch: true,
        locale: "fr-FR",
      });
      const page = await contexte.newPage();
      await page.goto(chemin);
      await expect(page.getByRole("heading", { level: 1 }).first()).toBeVisible();
      await page.waitForLoadState("networkidle");
      const largeur = await page.evaluate(() => document.documentElement.scrollWidth);
      expect(largeur, chemin).toBeLessThanOrEqual(360);
      await contexte.close();
    });
  }
});

test("réseau limité : le bandeau de confiance s'affiche en moins de 3 s", async ({ page }) => {
  // Session déjà ouverte (état chargé) ; la limitation s'applique avant la navigation.
  const cdp = await page.context().newCDPSession(page);
  await cdp.send("Network.enable");
  await cdp.send("Network.emulateNetworkConditions", {
    offline: false,
    latency: 300,
    downloadThroughput: (1.6 * 1024 * 1024) / 8,
    uploadThroughput: (750 * 1024) / 8,
  });
  const debut = Date.now();
  await page.goto("/", { waitUntil: "commit" });
  await page.getByRole("status", { name: "Fiabilité des prévisions" }).waitFor({ state: "visible", timeout: 10_000 });
  const duree = Date.now() - debut;
  console.log(`bandeau visible après ${duree} ms`);
  expect(duree).toBeLessThan(3000);
});
