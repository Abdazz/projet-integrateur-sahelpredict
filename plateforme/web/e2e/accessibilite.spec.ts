import AxeBuilder from "@axe-core/playwright";
import { expect, test } from "@playwright/test";
import { ETAT_SESSION, ETAT_SESSION_ADMIN, ID_BOROMO, ORIGINE, fixerTheme, moisLointain } from "./aides";

// Normes visées : WCAG 2.2 niveaux A et AA.
const ETIQUETTES = ["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22aa"];

type Session = "aucune" | "analyste" | "administrateur";

/** `repere` : élément du lot 3 qui doit figurer sur la page analysée (nom accessible d'un titre ou d'un bouton). */
type Repere = { role: "heading" | "button"; nom: string };

// Jeton factice : la page ne contacte pas l'API au chargement (rien ne change sans clic), le formulaire s'affiche.
const JETON_FACTICE = "e2e-jeton-factice-jamais-envoye";

const PAGES: { chemin: string; session: Session; repere?: Repere }[] = [
  { chemin: "/connexion", session: "aucune" },
  // Désabonnement : page publique, ouverte depuis le courriel sans session (formulaire, puis lien incomplet).
  { chemin: `/desabonnement?jeton=${JETON_FACTICE}`, session: "aucune", repere: { role: "button", nom: "Ne plus recevoir ces courriels" } },
  { chemin: "/desabonnement", session: "aucune" },
  { chemin: "/", session: "analyste", repere: { role: "heading", nom: "Vos marchés suivis" } },
  // Accueil en état « données trop anciennes » (bandeau, message sans horizon, aucune prévision).
  { chemin: `/?reunion=${moisLointain()}`, session: "analyste" },
  { chemin: "/carte", session: "analyste" },
  { chemin: "/marches", session: "analyste" },
  { chemin: `/marches/${ID_BOROMO}`, session: "analyste", repere: { role: "button", nom: "Suivre ce marché" } },
  { chemin: "/selection", session: "analyste" },
  { chemin: "/regions", session: "analyste" },
  { chemin: "/suivi", session: "analyste" },
  { chemin: "/methode", session: "analyste" },
  { chemin: "/compte", session: "analyste", repere: { role: "heading", nom: "Notifications et marchés suivis" } },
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

    for (const { chemin, session, repere } of PAGES) {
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
        // Aucun renvoi (vers /connexion en particulier) : la page analysée est bien celle demandée.
        expect(new URL(page.url()).pathname, "page servie sans renvoi").toBe(new URL(chemin, ORIGINE).pathname);
        if (repere) await expect(page.getByRole(repere.role, { name: repere.nom, exact: true })).toBeVisible();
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
