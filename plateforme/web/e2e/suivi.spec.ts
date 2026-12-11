import { expect, test } from "@playwright/test";
import { ETAT_SESSION } from "./aides";

// Page de suivi de la fiabilité, état vide d'aujourd'hui (aucun mois cible arrivé depuis novembre 2026) :
// message exact de la décision 5, renvoi au lot final de la page Méthode, bascule d'horizon portée par l'adresse.
test.use({ storageState: ETAT_SESSION });

const NBSP = " ";
const MESSAGE_VIDE =
  `Aucun mois de suivi pour l'instant${NBSP}: les prix de novembre 2026 sont attendus entre mi-décembre et fin janvier.`;

test("état vide : message exact et lien vers le lot final", async ({ page }) => {
  await page.goto("/suivi");
  await expect(page.getByRole("heading", { level: 1, name: "Suivi des prévisions" })).toBeVisible();
  await expect(page.getByText(MESSAGE_VIDE, { exact: true })).toBeVisible();
  await expect(page.getByRole("table")).toHaveCount(0);
  const lien = page.getByRole("link", { name: "Lire le résultat du lot final dans la page Méthode" });
  await expect(lien).toHaveAttribute("href", "/methode#lot-final");
  await lien.click();
  await expect(page).toHaveURL(/\/methode#lot-final$/);
  await expect(page.locator("#lot-final")).toBeVisible();
});

test("bascule « à 4 mois » reflétée dans l'adresse", async ({ page }) => {
  await page.goto("/suivi");
  const horizons = page.getByRole("navigation", { name: "Horizon du suivi" });
  await expect(horizons.getByRole("link", { name: "à 3 mois" })).toHaveAttribute("aria-current", "true");
  await horizons.getByRole("link", { name: "à 4 mois" }).click();
  await expect(page).toHaveURL(/\/suivi\?horizon=4$/);
  await expect(horizons.getByRole("link", { name: "à 4 mois" })).toHaveAttribute("aria-current", "true");
  await expect(horizons.getByRole("link", { name: "à 3 mois" })).not.toHaveAttribute("aria-current", "true");
  await expect(page.getByText(MESSAGE_VIDE, { exact: true })).toBeVisible();
});
