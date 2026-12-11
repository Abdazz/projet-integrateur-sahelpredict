import { statSync } from "node:fs";
import { expect, test } from "@playwright/test";
import { formatMois } from "../src/lib/format";
import { COURRIEL, ID_BOROMO, moisCourant, moisReunionParDefaut, moisSuivant, ouvrirSession, motDePasse, retirerBoromo } from "./aides";

// Parcours complet d'un analyste, dans l'ordre d'une réunion : connexion, accueil, carte, fiche,
// sélection avec note, export PDF, thème, déconnexion. Le test commence sans session.
test.use({ storageState: { cookies: [], origins: [] } });

test.afterAll(async ({ browser }) => {
  // Isolement : la sélection du compte e2e est remise à zéro, quel que soit le résultat du test.
  const contexte = await browser.newContext();
  await ouvrirSession(contexte);
  await retirerBoromo(contexte);
  await contexte.close();
});

test("parcours de l'analyste, de la connexion à la déconnexion", async ({ page }) => {
  // Connexion par le formulaire.
  await page.goto("/");
  await expect(page).toHaveURL(/\/connexion/);
  await page.getByLabel("Adresse de courriel").fill(COURRIEL);
  await page.locator('input[name="mot_de_passe"]').fill(motDePasse());
  await page.getByRole("button", { name: "Se connecter" }).click();

  // Accueil : réunion qui a des prévisions (le mois courant s'il en a, sinon la plus récente publiée) et bandeau
  // de fiabilité. Quand le mois courant est en « données trop anciennes » (aucune prévision, aucun bouton de
  // sélection), la réunion est choisie par l'adresse ; les liens de l'en-tête conservent ensuite `?reunion=`.
  await expect(page).not.toHaveURL(/\/connexion/);
  const mois = await moisReunionParDefaut(page.context());
  if (mois !== moisCourant()) await page.goto(`/?reunion=${mois}`);
  await expect(page.getByRole("heading", { level: 1 })).toContainText(
    new RegExp(`Réunion de ${formatMois(mois)}\\s*:\\s*prévisions pour ${formatMois(moisSuivant(mois))}`),
  );
  await expect(page.getByRole("status", { name: "Fiabilité des prévisions" })).toContainText(
    "Fiabilité récente en cours de mesure",
  );

  // Carte, puis fiche de Boromo par la liste textuelle.
  await page.getByRole("navigation", { name: "Navigation principale" }).getByRole("link", { name: "Carte" }).click();
  await expect(page.getByRole("heading", { level: 1, name: "Carte des marchés" })).toBeVisible();
  await page.getByRole("button", { name: "Afficher la liste" }).click();
  await page.getByRole("table").getByRole("link", { name: "Boromo", exact: true }).click();
  await expect(page).toHaveURL(new RegExp(`/marches/${ID_BOROMO}`));
  await expect(page.getByRole("heading", { level: 1 })).toContainText("Boromo");

  // Ajout de Boromo (mil) à la sélection.
  await page.getByRole("button", { name: /Ajouter à ma sélection.*Boromo, Mil/i }).click();
  await expect(page.getByRole("button", { name: /Retirer de ma sélection.*Boromo, Mil/i })).toBeVisible();

  // Ma sélection : note enregistrée à la sortie du champ, conservée après rechargement.
  await page.getByRole("navigation", { name: "Navigation principale" }).getByRole("link", { name: "Ma sélection" }).click();
  await expect(page.getByRole("heading", { level: 1, name: "Ma sélection" })).toBeVisible();
  const note = page.getByLabel("Note pour Boromo, Mil");
  await note.fill("Vérifier le prix au marché de Boromo avant la réunion.");
  await note.blur();
  await expect(page.getByText("Enregistré", { exact: true })).toBeVisible();
  await page.reload();
  await expect(page.getByLabel("Note pour Boromo, Mil")).toHaveValue(
    "Vérifier le prix au marché de Boromo avant la réunion.",
  );

  // Note PDF : nom du fichier et taille.
  const [telechargement] = await Promise.all([
    page.waitForEvent("download"),
    page.getByRole("link", { name: /Télécharger la note \(PDF\)/ }).click(),
  ]);
  expect(telechargement.suggestedFilename()).toBe(`SahelPredict_note_${mois}.pdf`);
  const chemin = await telechargement.path();
  expect(statSync(chemin).size).toBeGreaterThan(10 * 1024);

  // Thème : la classe dark est posée sur <html> et persiste après rechargement.
  const html = page.locator("html");
  await page.getByRole("button", { name: "Passer en mode sombre" }).click();
  await expect(html).toHaveClass(/\bdark\b/);
  await page.reload();
  await expect(html).toHaveClass(/\bdark\b/);
  await page.getByRole("button", { name: "Passer en mode clair" }).click();
  await expect(html).not.toHaveClass(/\bdark\b/);

  // Déconnexion.
  await page.getByRole("button", { name: /Compte e2e/ }).click();
  await page.getByRole("button", { name: "Se déconnecter" }).click();
  await expect(page).toHaveURL(/\/connexion/);
});
