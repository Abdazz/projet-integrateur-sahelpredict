import { expect, test } from "@playwright/test";
import { ETAT_SESSION, ETAT_SESSION_ADMIN, ID_BOROMO } from "./aides";

test.use({ storageState: ETAT_SESSION });

test.describe("mobile 360 × 740", () => {
  // Un contexte par page : session de l'analyste, de l'administrateur pour l'espace d'administration, ou aucune pour
  // la page publique de désabonnement (ouverte depuis le courriel ; jeton factice, rien n'est envoyé sans clic).
  const SANS_SESSION = { cookies: [], origins: [] };
  const PAGES = [
    { chemin: "/", etat: ETAT_SESSION },
    { chemin: "/desabonnement?jeton=e2e-jeton-factice-jamais-envoye", etat: SANS_SESSION },
    { chemin: "/compte", etat: ETAT_SESSION },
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

// En-tête à 1 280 × 800 : le libellé de la réunion n'est pas tronqué (le plus long possible, « septembre AAAA (mois en
// cours) », tient aussi) et la navigation tient sur une ligne, pour l'analyste et pour l'administrateur.
for (const [role, etat] of [["analyste", ETAT_SESSION], ["administrateur", ETAT_SESSION_ADMIN]] as const) {
  test(`en-tête à 1 280 px (${role}) : réunion lisible en entier, navigation sur une ligne`, async ({ browser }) => {
    const contexte = await browser.newContext({ storageState: etat, viewport: { width: 1280, height: 800 }, locale: "fr-FR" });
    const page = await contexte.newPage();
    await page.goto("/suivi");
    await page.waitForLoadState("networkidle");
    const mesure = await page.evaluate(() => {
      const choix = document.querySelector("header select") as HTMLSelectElement;
      const style = getComputedStyle(choix);
      const place = choix.clientWidth - parseFloat(style.paddingLeft) - parseFloat(style.paddingRight);
      const crayon = document.createElement("canvas").getContext("2d")!;
      crayon.font = `${style.fontWeight} ${style.fontSize} ${style.fontFamily}`;
      const largeur = (t: string) => Math.ceil(crayon.measureText(t).width);
      const liens = [...document.querySelectorAll('nav[aria-label="Navigation principale"] a')];
      return {
        scrollWidth: choix.scrollWidth,
        clientWidth: choix.clientWidth,
        place,
        affiche: largeur(choix.options[choix.selectedIndex]?.text ?? ""),
        plusLong: largeur("septembre 2026 (mois en cours)"),
        lignes: new Set(liens.map((a) => Math.round(a.getBoundingClientRect().top))).size,
        liens: liens.length,
      };
    });
    expect(mesure.scrollWidth).toBeLessThanOrEqual(mesure.clientWidth);
    expect(mesure.affiche, "libellé affiché").toBeLessThanOrEqual(mesure.place);
    expect(mesure.plusLong, "libellé le plus long").toBeLessThanOrEqual(mesure.place);
    expect(mesure.liens).toBeGreaterThanOrEqual(role === "administrateur" ? 8 : 7);
    expect(mesure.lignes, "navigation sur une ligne").toBe(1);
    await contexte.close();
  });
}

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
