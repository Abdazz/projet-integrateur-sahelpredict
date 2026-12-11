import { expect, test } from "@playwright/test";
import { ETAT_SESSION, ID_BOROMO, moisLointain } from "./aides";

// Réunion lointaine (horizon de 5 mois ou plus) : chaque page montre le bandeau « données trop anciennes »
// et aucun tableau vide qui laisserait croire à l'absence de risque.
test.use({ storageState: ETAT_SESSION });

const PAGES = ["/", "/carte", "/marches", "/regions", "/selection", `/marches/${ID_BOROMO}`];

for (const chemin of PAGES) {
  test(`${chemin} : données trop anciennes, bandeau et aucune prévision`, async ({ page }) => {
    const reponse = await page.request.get(`/api/v1/reunions/${moisLointain()}`);
    expect(reponse.ok()).toBeTruthy();
    expect((await reponse.json()).etat.etat).toBe("donnees_trop_anciennes");

    await page.goto(`${chemin}?reunion=${moisLointain()}`);
    const bandeau = page.getByRole("status", { name: "Fiabilité des prévisions" });
    await expect(bandeau).toHaveAttribute("data-etat", "donnees_trop_anciennes");
    await expect(bandeau).toContainText("datent de trop longtemps");
    if (chemin.startsWith("/marches/")) {
      // La fiche garde l'historique des prix observés et la qualité des données, sans aucune prévision.
      await expect(page.getByRole("list", { name: "Prévisions par céréale" })).toHaveCount(0);
      await expect(page.getByRole("button", { name: /Ajouter à ma sélection/ })).toHaveCount(0);
    } else {
      await expect(page.getByRole("table")).toHaveCount(0);
    }
    await expect(page.getByText(/Aucun risque de hausse/)).toHaveCount(0);
  });
}
