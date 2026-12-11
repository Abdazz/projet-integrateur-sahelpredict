import { expect, test } from "@playwright/test";
import { ID_BOROMO, ORIGINE } from "./aides";

// Session expirée ou révoquée : le cookie existe mais l'API répond 401. Chaque page doit renvoyer
// vers /connexion?suite=<page>, jamais afficher « Service momentanément indisponible ».
const PAGES = ["/", "/carte", "/marches", "/selection", "/compte", "/regions", "/methode", `/marches/${ID_BOROMO}`];

test.use({ storageState: { cookies: [], origins: [] } });

for (const chemin of PAGES) {
  test(`${chemin} avec une session invalide renvoie à la connexion`, async ({ page, context }) => {
    await context.addCookies([
      { name: "sp_session", value: "jeton-invalide-ou-revoque", url: ORIGINE, httpOnly: true, sameSite: "Lax" },
    ]);
    await page.goto(chemin);
    const attendu = chemin === "/" ? /\/connexion$/ : new RegExp(`/connexion\\?suite=${encodeURIComponent(chemin)}$`);
    await expect(page).toHaveURL(attendu);
    await expect(page.getByRole("button", { name: "Se connecter" })).toBeVisible();
    await expect(page.getByText("Service momentanément indisponible")).toHaveCount(0);
  });
}
