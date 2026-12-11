import { expect, test } from "@playwright/test";
import { ETAT_SESSION, ID_BOROMO } from "./aides";

test.use({ storageState: ETAT_SESSION });

test.describe("mobile 360 × 740", () => {
  test.use({ viewport: { width: 360, height: 740 }, isMobile: true, hasTouch: true });

  for (const chemin of ["/", "/marches", `/marches/${ID_BOROMO}`]) {
    test(`${chemin} ne déborde pas horizontalement`, async ({ page }) => {
      await page.goto(chemin);
      await expect(page.getByRole("heading", { level: 1 }).first()).toBeVisible();
      await page.waitForLoadState("networkidle");
      const largeur = await page.evaluate(() => document.documentElement.scrollWidth);
      expect(largeur).toBeLessThanOrEqual(360);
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
