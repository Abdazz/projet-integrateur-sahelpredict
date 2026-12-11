import { expect, type BrowserContext, type Page } from "@playwright/test";

export const COURRIEL = "e2e@sahelpredict.local";
export const ORIGINE = process.env.SAHELPREDICT_E2E_URL ?? "http://localhost:3000";
/** Fichier d'état d'une session déjà ouverte (écrit par la préparation, jamais versionné). */
export const ETAT_SESSION = "e2e/.auth/session.json";
export const ID_BOROMO = 3364;

export function motDePasse(): string {
  const mdp = process.env.SAHELPREDICT_E2E_MDP;
  if (!mdp) throw new Error("SAHELPREDICT_E2E_MDP absent : la préparation globale ne s'est pas exécutée.");
  return mdp;
}

/** Ouvre une session par l'API (cookie posé dans le contexte). L'en-tête Origin est exigé par l'API. */
export async function ouvrirSession(contexte: BrowserContext): Promise<void> {
  const reponse = await contexte.request.post(`${ORIGINE}/api/v1/auth/connexion`, {
    data: { courriel: COURRIEL, mot_de_passe: motDePasse() },
    headers: { origin: ORIGINE },
  });
  expect(reponse.ok(), `connexion e2e : statut ${reponse.status()}`).toBeTruthy();
}

/** Mois suivant (« 2026-12 » donne « 2027-01 »). */
export function moisSuivant(mois: string): string {
  const [a, m] = mois.split("-").map(Number);
  return m === 12 ? `${a + 1}-01` : `${a}-${String(m + 1).padStart(2, "0")}`;
}

/**
 * Réunion affichée par défaut, calculée comme l'application : le mois courant (UTC) si l'API le sert,
 * sinon la plus récente publiée. Jamais de mois codé en dur : les tests passent d'un mois à l'autre.
 * `contexte` doit porter une session ouverte.
 */
export async function moisReunionParDefaut(contexte: BrowserContext): Promise<string> {
  const maintenant = new Date();
  const courant = `${maintenant.getUTCFullYear()}-${String(maintenant.getUTCMonth() + 1).padStart(2, "0")}`;
  const reponse = await contexte.request.get(`${ORIGINE}/api/v1/reunions/${courant}`);
  if (reponse.ok()) return courant;
  const publiees = (await (await contexte.request.get(`${ORIGINE}/api/v1/reunions`)).json()) as { mois_reunion: string }[];
  if (publiees.length === 0) throw new Error("Aucune réunion publiée : lancer python -m taches.initialiser.");
  return publiees[0].mois_reunion;
}

/** Retire Boromo (mil) de la sélection de la réunion par défaut : isolement des tests entre deux exécutions. */
export async function retirerBoromo(contexte: BrowserContext, mois?: string): Promise<void> {
  const reunion = mois ?? (await moisReunionParDefaut(contexte));
  await contexte.request.delete(`${ORIGINE}/api/v1/selections/${reunion}/${ID_BOROMO}/mil`, {
    headers: { origin: ORIGINE },
  });
}

/** Choisit le thème avant le premier script de la page (clé de next-themes). */
export async function fixerTheme(page: Page, theme: "light" | "dark"): Promise<void> {
  await page.addInitScript((t) => window.localStorage.setItem("theme", t), theme);
}
