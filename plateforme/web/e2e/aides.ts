import { execFileSync, type ExecFileSyncOptions } from "node:child_process";
import path from "node:path";
import { expect, type BrowserContext, type Page } from "@playwright/test";

export const COURRIEL = "e2e@sahelpredict.local";
/** Compte administrateur des tests (rôle administrateur, mot de passe tiré au hasard à chaque exécution). */
export const COURRIEL_ADMIN = "e2e-admin@sahelpredict.local";
/** Domaine des demandes d'accès créées par les tests (comptes supprimés à la fin du test et à la préparation). */
export const DOMAINE_DEMANDES = "e2e.sahelpredict.local";
export const ORIGINE = process.env.SAHELPREDICT_E2E_URL ?? "http://localhost:3000";
/** Fichier d'état d'une session déjà ouverte (écrit par la préparation, jamais versionné). */
export const ETAT_SESSION = "e2e/.auth/session.json";
/** Session ouverte du compte administrateur (jamais versionnée). */
export const ETAT_SESSION_ADMIN = "e2e/.auth/session-admin.json";
/** Fichiers de travail des tests (sauvegarde de la base, fichier fabriqué) : jamais versionnés. */
export const DOSSIER_TMP = path.resolve(__dirname, ".tmp");
export const COMPOSE = path.resolve(__dirname, "../../docker-compose.yml");
/** Boîte de réception de développement (Mailpit), boucle locale seulement. */
export const MAILPIT = process.env.SAHELPREDICT_E2E_MAILPIT ?? "http://127.0.0.1:8025";
export const ID_BOROMO = 3364;

export function motDePasse(): string {
  const mdp = process.env.SAHELPREDICT_E2E_MDP;
  if (!mdp) throw new Error("SAHELPREDICT_E2E_MDP absent : la préparation globale ne s'est pas exécutée.");
  return mdp;
}

export function motDePasseAdmin(): string {
  const mdp = process.env.SAHELPREDICT_E2E_MDP_ADMIN;
  if (!mdp) throw new Error("SAHELPREDICT_E2E_MDP_ADMIN absent : la préparation globale ne s'est pas exécutée.");
  return mdp;
}

/** Commande `docker compose exec -T <service> ...` sur la pile de démonstration (sortie standard renvoyée). */
export function dansService(
  service: string,
  args: string[],
  options: { entree?: string | Buffer; env?: string[]; sortie?: number } = {},
): string {
  const opts: ExecFileSyncOptions = {
    input: options.entree,
    encoding: "utf8",
    maxBuffer: 256 * 1024 * 1024,
    stdio: ["pipe", options.sortie ?? "pipe", "pipe"],
  };
  const sortie = execFileSync(
    "docker",
    ["compose", "-f", COMPOSE, "exec", "-T", ...(options.env ?? []).flatMap((v) => ["-e", v]), service, ...args],
    opts,
  );
  return typeof sortie === "string" ? sortie : (sortie?.toString("utf8") ?? "");
}

/** Requête SQL en lecture sur la base de démonstration (valeurs séparées par « | », une ligne par enregistrement). */
export function sql(requete: string): string {
  return dansService("db", ["psql", "-U", "sahelpredict", "-d", "sahelpredict", "-Atc", requete]).trim();
}

/** Mois courant (UTC), au format AAAA-MM. */
export function moisCourant(): string {
  const maintenant = new Date();
  return `${maintenant.getUTCFullYear()}-${String(maintenant.getUTCMonth() + 1).padStart(2, "0")}`;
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

/** Réunion lointaine (12 mois après le mois courant) : horizon de 5 mois ou plus, état « données trop anciennes ». */
export function moisLointain(): string {
  let mois = moisCourant();
  for (let i = 0; i < 12; i += 1) mois = moisSuivant(mois);
  return mois;
}

/**
 * Réunion des étapes qui sélectionnent un marché : le mois courant (UTC) seulement s'il a des prévisions,
 * sinon la réunion publiée la plus récente (qui en a toujours). Un mois courant en « données trop anciennes »
 * (aucune prévision, aucun bouton « Ajouter à ma sélection ») n'est donc jamais choisi. Jamais de mois codé
 * en dur : les tests passent d'un mois à l'autre. `contexte` doit porter une session ouverte.
 */
export async function moisReunionParDefaut(contexte: BrowserContext): Promise<string> {
  const courant = moisCourant();
  const reponse = await contexte.request.get(`${ORIGINE}/api/v1/reunions/${courant}`);
  if (reponse.ok() && ((await reponse.json()) as { lignes: unknown[] }).lignes.length > 0) return courant;
  const publiees = (await (await contexte.request.get(`${ORIGINE}/api/v1/reunions`)).json()) as { mois_reunion: string }[];
  if (publiees.length === 0) throw new Error("Aucune réunion publiée : lancer python -m taches.initialiser.");
  return publiees[0].mois_reunion;
}

/** Ouvre une session administrateur par l'API (cookie posé dans le contexte). */
export async function ouvrirSessionAdmin(contexte: BrowserContext): Promise<void> {
  const reponse = await contexte.request.post(`${ORIGINE}/api/v1/auth/connexion`, {
    data: { courriel: COURRIEL_ADMIN, mot_de_passe: motDePasseAdmin() },
    headers: { origin: ORIGINE },
  });
  expect(reponse.ok(), `connexion e2e administrateur : statut ${reponse.status()}`).toBeTruthy();
}

type MessageMailpit = { ID: string; To: { Address: string }[]; Subject: string };

/** Attend un courriel adressé à `destinataire` dans Mailpit et renvoie son texte (30 s au plus). */
export async function courrielRecu(contexte: BrowserContext, destinataire: string): Promise<{ sujet: string; texte: string }> {
  let trouve: MessageMailpit | undefined;
  await expect
    .poll(
      async () => {
        const r = await contexte.request.get(`${MAILPIT}/api/v1/messages?limit=200`);
        const corps = (await r.json()) as { messages: MessageMailpit[] };
        trouve = corps.messages.find((m) => (m.To ?? []).some((t) => t.Address.toLowerCase() === destinataire.toLowerCase()));
        return trouve !== undefined;
      },
      { timeout: 30_000, message: `courriel pour ${destinataire} attendu dans Mailpit` },
    )
    .toBe(true);
  const detail = (await (await contexte.request.get(`${MAILPIT}/api/v1/message/${trouve!.ID}`)).json()) as { Text: string };
  return { sujet: trouve!.Subject, texte: detail.Text };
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
