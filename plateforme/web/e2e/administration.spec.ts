import { expect, test, type APIRequestContext, type Page } from "@playwright/test";
import { DOMAINE_DEMANDES, ETAT_SESSION, ETAT_SESSION_ADMIN, ORIGINE, courrielRecu } from "./aides";

// Espace d'administration : garde (404 pour un utilisateur), validation et refus d'une demande d'accès avec les
// courriels capturés par Mailpit, journal d'audit filtré. Les demandes créées ici sont supprimées à la fin.
const PAGES_ADMIN = ["/admin", "/admin/comptes", "/admin/publications", "/admin/surveillance", "/admin/journal"];


test.describe("utilisateur sans rôle d'administrateur", () => {
  test.use({ storageState: ETAT_SESSION });

  for (const chemin of PAGES_ADMIN) {
    test(`${chemin} renvoie 404 et l'en-tête n'a pas d'entrée « Administration »`, async ({ page }) => {
      const reponse = await page.goto(chemin);
      expect(reponse?.status()).toBe(404);
      const navigation = page.getByRole("navigation", { name: "Navigation principale" });
      await expect(navigation.getByRole("link", { name: "Réunion" })).toBeVisible();
      await expect(navigation.getByRole("link", { name: "Administration" })).toHaveCount(0);
      await expect(page.getByRole("link", { name: "Administration" })).toHaveCount(0);
    });
  }
});

test.describe("administrateur", () => {
  test.use({ storageState: ETAT_SESSION_ADMIN });

  const suffixe = `${Date.now()}`;
  const demandes = {
    acceptee: { nom: `Demande acceptée ${suffixe}`, courriel: `acceptee-${suffixe}@${DOMAINE_DEMANDES}` },
    refusee: { nom: `Demande refusée ${suffixe}`, courriel: `refusee-${suffixe}@${DOMAINE_DEMANDES}` },
  };

  async function demander(requete: APIRequestContext, d: { nom: string; courriel: string }): Promise<void> {
    const r = await requete.post(`${ORIGINE}/api/v1/auth/demande-acces`, {
      data: { nom: d.nom, organisation: "ONG des tests", fonction: "Analyste", courriel: d.courriel, motif: "Essai de bout en bout" },
      headers: { origin: ORIGINE },
    });
    expect(r.status(), `demande d'accès : statut ${r.status()}`).toBe(202);
  }

  async function ouvrirDemande(page: Page, courriel: string): Promise<void> {
    await page.goto(`/admin/comptes?statut=en_attente&recherche=${encodeURIComponent(courriel)}`);
    await expect(page.getByRole("heading", { level: 1, name: "Comptes" })).toBeVisible();
    await expect(page.getByRole("table", { name: "Comptes utilisateurs" })).toContainText(courriel);
  }

  test.afterAll(async ({ browser }) => {
    // Isolement : les deux comptes créés par ce test sont supprimés par l'API d'administration (le validé est
    // d'abord désactivé), quel que soit le résultat du test.
    const contexte = await browser.newContext({ storageState: ETAT_SESSION_ADMIN });
    const entetes = { origin: ORIGINE };
    for (const { courriel } of Object.values(demandes)) {
      const r = await contexte.request.get(`${ORIGINE}/api/v1/admin/comptes?recherche=${encodeURIComponent(courriel)}`);
      if (!r.ok()) continue;
      const resultat = (await r.json()) as { elements: { id: number; statut: string }[] };
      for (const c of resultat.elements) {
        if (c.statut === "actif") await contexte.request.post(`${ORIGINE}/api/v1/admin/comptes/${c.id}/desactiver`, { headers: entetes });
        if (c.statut === "en_attente") await contexte.request.post(`${ORIGINE}/api/v1/admin/comptes/${c.id}/refuser`, { headers: entetes, data: { motif: "Nettoyage des tests" } });
        await contexte.request.delete(`${ORIGINE}/api/v1/admin/comptes/${c.id}`, { headers: entetes });
      }
    }
    await contexte.close();
  });

  test("l'en-tête montre l'entrée « Administration »", async ({ page }) => {
    await page.goto("/admin");
    await expect(page.getByRole("heading", { level: 1 })).toBeVisible();
    await expect(
      page.getByRole("navigation", { name: "Navigation principale" }).getByRole("link", { name: "Administration" }),
    ).toHaveAttribute("aria-current", "page");
  });

  test("validation d'une demande d'accès : lien de choix du mot de passe envoyé", async ({ page, playwright }) => {
    const anonyme = await playwright.request.newContext();
    await demander(anonyme, demandes.acceptee);
    await anonyme.dispose();

    await ouvrirDemande(page, demandes.acceptee.courriel);
    await page.getByRole("button", { name: `Valider la demande de ${demandes.acceptee.nom}` }).click();
    await expect(page.getByRole("status").filter({ hasText: `Demande de ${demandes.acceptee.nom} validée` })).toBeVisible();

    const { texte } = await courrielRecu(page.context(), demandes.acceptee.courriel);
    expect(texte).toContain("/reinitialiser?jeton=");
  });

  test("refus d'une demande d'accès avec motif : courriel avec le motif, entrée du journal", async ({ page, playwright }) => {
    const anonyme = await playwright.request.newContext();
    await demander(anonyme, demandes.refusee);
    await anonyme.dispose();

    await ouvrirDemande(page, demandes.refusee.courriel);
    await page.getByRole("button", { name: `Refuser la demande de ${demandes.refusee.nom}` }).click();
    const dialogue = page.getByRole("dialog");
    await dialogue.getByLabel("Motif du refus (obligatoire)").fill("Organisation inconnue");
    await dialogue.getByRole("button", { name: "Refuser la demande" }).click();
    await expect(dialogue).toBeHidden();
    await expect(page.getByRole("status").filter({ hasText: `Demande de ${demandes.refusee.nom} refusée` })).toBeVisible();

    const { texte } = await courrielRecu(page.context(), demandes.refusee.courriel);
    expect(texte).toContain("Organisation inconnue");

    // Entrée du journal propre à cette exécution : la ligne « Compte refusé » qui vise le compte refusé ici.
    const r = await page.context().request.get(
      `${ORIGINE}/api/v1/admin/comptes?recherche=${encodeURIComponent(demandes.refusee.courriel)}`,
    );
    const { elements } = (await r.json()) as { elements: { id: number; statut: string }[] };
    expect(elements).toHaveLength(1);
    expect(elements[0].statut).toBe("refuse");
    await page.goto("/admin/journal?action=compte_refuse");
    await expect(page.getByRole("heading", { level: 1, name: "Journal d'audit" })).toBeVisible();
    const ligne = page.getByRole("table").getByRole("row").filter({ hasText: `compte:${elements[0].id}` });
    await expect(ligne).toHaveCount(1);
    await expect(ligne).toContainText("Compte refusé");
  });
});

test("dépôt de plus de 51 Mio refusé par Caddy (413) avant d'atteindre l'API", async ({ playwright }) => {
  // Sans session : si la requête atteignait l'API, elle répondrait 401. Le 413 vient donc du relais.
  const anonyme = await playwright.request.newContext();
  const r = await anonyme.post(`${ORIGINE}/api/v1/admin/publications/preparations`, {
    headers: { origin: ORIGINE },
    multipart: { fichier: { name: "wfp_food_prices_bfa.csv", mimeType: "text/csv", buffer: Buffer.alloc(53 * 1024 * 1024, 0x41) } },
  });
  expect(r.status()).toBe(413);
  await anonyme.dispose();
});
