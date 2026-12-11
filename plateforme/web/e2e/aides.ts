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

/** Retire Boromo (mil) de la sélection du mois de réunion : isolement des tests entre deux exécutions. */
export async function retirerBoromo(contexte: BrowserContext, mois = "2026-12"): Promise<void> {
  await contexte.request.delete(`${ORIGINE}/api/v1/selections/${mois}/${ID_BOROMO}/mil`, {
    headers: { origin: ORIGINE },
  });
}

/** Choisit le thème avant le premier script de la page (clé de next-themes). */
export async function fixerTheme(page: Page, theme: "light" | "dark"): Promise<void> {
  await page.addInitScript((t) => window.localStorage.setItem("theme", t), theme);
}
