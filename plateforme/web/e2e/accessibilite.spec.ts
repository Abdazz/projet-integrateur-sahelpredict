import AxeBuilder from "@axe-core/playwright";
import { expect, test } from "@playwright/test";
import { ETAT_SESSION, ETAT_SESSION_ADMIN, ID_BOROMO, fixerTheme, moisLointain } from "./aides";

// Normes visées : WCAG 2.2 niveaux A et AA.
const ETIQUETTES = ["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22aa"];

type Session = "aucune" | "analyste" | "administrateur";

const PAGES: { chemin: string; session: Session }[] = [
  { chemin: "/connexion", session: "aucune" },
  { chemin: "/", session: "analyste" },
  // Accueil en état « données trop anciennes » (bandeau, message sans horizon, aucune prévision).
  { chemin: `/?reunion=${moisLointain()}`, session: "analyste" },
  { chemin: "/carte", session: "analyste" },
  { chemin: "/marches", session: "analyste" },
  { chemin: `/marches/${ID_BOROMO}`, session: "analyste" },
  { chemin: "/selection", session: "analyste" },
  { chemin: "/regions", session: "analyste" },
  { chemin: "/suivi", session: "analyste" },
  { chemin: "/methode", session: "analyste" },
  { chemin: "/compte", session: "analyste" },
  // Espace d'administration : session du compte administrateur e2e.
  { chemin: "/admin", session: "administrateur" },
  { chemin: "/admin/comptes", session: "administrateur" },
  { chemin: "/admin/publications", session: "administrateur" },
  { chemin: "/admin/surveillance", session: "administrateur" },
  { chemin: "/admin/journal", session: "administrateur" },
];

function etatDeSession(session: Session) {
  if (session === "aucune") return { cookies: [], origins: [] };
  return session === "analyste" ? ETAT_SESSION : ETAT_SESSION_ADMIN;
}

for (const theme of ["light", "dark"] as const) {
  test.describe(`accessibilité, thème ${theme === "light" ? "clair" : "sombre"}`, () => {
    test.use({ storageState: ETAT_SESSION, colorScheme: theme });

    for (const { chemin, session } of PAGES) {
      test(`${chemin} sans violation WCAG 2.2 A et AA`, async ({ browser }) => {
        // La page de connexion se teste sans session (sinon l'accueil serait servi à la place) ;
        // les pages d'administration avec la session de l'administrateur (404 pour tout autre compte).
        const contexte = await browser.newContext({
          storageState: etatDeSession(session),
          colorScheme: theme,
          locale: "fr-FR",
        });
        const page = await contexte.newPage();
        await fixerTheme(page, theme);
        await page.goto(chemin);
        await expect(page.getByRole("heading", { level: 1 }).first()).toBeVisible();
        await expect(page.locator("html")).toHaveClass(theme === "dark" ? /\bdark\b/ : /^((?!\bdark\b).)*$/);
        // Laisse les graphiques et la carte s'afficher avant l'analyse.
        await page.waitForLoadState("networkidle");

        const resultat = await new AxeBuilder({ page }).withTags(ETIQUETTES).analyze();
        expect(resultat.passes.length, "axe doit avoir évalué des règles").toBeGreaterThan(10);
        const resume = resultat.violations.map(
          (v) => `${v.id} (${v.impact}) : ${v.nodes.map((n) => n.target.join(" ")).slice(0, 5).join(" | ")}`,
        );
        expect(resume, `${chemin} (${theme})`).toEqual([]);
        await contexte.close();
      });
    }
  });
}
