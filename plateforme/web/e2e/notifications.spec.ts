import { rmSync } from "node:fs";
import path from "node:path";
import { expect, test, type APIRequestContext, type BrowserContext } from "@playwright/test";
import {
  COURRIEL,
  DOSSIER_TMP,
  ETAT_SESSION,
  ETAT_SESSION_ADMIN,
  ID_BOROMO,
  MAILPIT,
  ORIGINE,
  moisReunionParDefaut,
  sql,
} from "./aides";
import {
  MOIS_NOUVEAU,
  REUNION,
  attendreFinDesEnvois,
  compterTablesControlees,
  dernierTravail,
  fabriquerFichier,
  lireReunions,
  preparerJusquALaRelecture,
  publierLeBrouillon,
  restaurerBase,
  sauvegarderBase,
  verifierBaseIntacte,
} from "./publication-commune";

// Lot 3 de bout en bout : l'analyste e2e suit deux marchés depuis leur fiche, les retrouve dans « Mon compte », dans
// la liste filtrée et sur l'accueil, puis active la préférence « courriel à chaque publication ». L'administrateur e2e
// publie un fichier fabriqué ; Mailpit reçoit pour l'analyste le courriel de la publication ; ouvrir le lien de
// désabonnement ne change rien (un antivirus ou un aperçu de messagerie fait de même), le clic sur le bouton
// désabonne ; la vue d'ensemble de l'administration compte l'envoi.
//
// Tout se passe entre une sauvegarde (pg_dump) et une restauration (pg_restore) de la base de démonstration, comme le
// test de publication du lot 2 (P10) : marchés suivis, préférence, prix de 2026-11, publication et lignes d'envoi
// disparaissent à la restauration ; l'égalité est contrôlée après. Mailpit (boîte de développement) garde le courriel.
test.describe.configure({ mode: "serial" });
test.setTimeout(300_000);

const SAUVEGARDE = path.join(DOSSIER_TMP, "sauvegarde-notifications.dump");
const FICHIER = path.join(DOSSIER_TMP, "pam_fabrique_notifications.csv");
const NBSP = " ";
const SUIVIS = [
  { id: ID_BOROMO, nom: "Boromo" },
  { id: 1803, nom: "Kaya" },
];
const SUJET = `SahelPredict${NBSP}: prévisions publiées pour la réunion de janvier 2027`;

let reunionsAvant = "";
let dernierTravailAvant = 0;
/** Lignes du journal d'audit, des publications et des comptes à l'instant de la sauvegarde. */
let tablesAvant: Record<string, string> = {};
let notificationsAvant = "";
/** Vrai seulement si CETTE exécution a écrit la sauvegarde : jamais de restauration d'une sauvegarde plus ancienne. */
let sauvegardeFaite = false;
/** Courriels déjà présents dans Mailpit pour l'analyste avant la publication (une exécution précédente). */
let dejaRecus = new Set<string>();

type MessageMailpit = { ID: string; To: { Address: string }[] | null; Subject: string };

async function messagesAnalyste(requete: APIRequestContext): Promise<MessageMailpit[]> {
  const r = await requete.get(`${MAILPIT}/api/v1/messages?limit=500`);
  expect(r.ok(), `Mailpit : statut ${r.status()}`).toBeTruthy();
  const { messages } = (await r.json()) as { messages: MessageMailpit[] };
  return messages.filter(
    (m) => m.Subject === SUJET && (m.To ?? []).some((t) => t.Address.toLowerCase() === COURRIEL.toLowerCase()),
  );
}

async function preferenceNotifications(contexte: BrowserContext): Promise<boolean> {
  const r = await contexte.request.get(`${ORIGINE}/api/v1/moi`);
  expect(r.ok(), `GET /moi : statut ${r.status()}`).toBeTruthy();
  return ((await r.json()) as { notifications_publication: boolean }).notifications_publication;
}

function compteAnalyste(): string {
  return sql(`SELECT id FROM comptes WHERE courriel = '${COURRIEL}'`);
}

test.beforeAll(async ({ browser, request }) => {
  // Refus si une sauvegarde est restée ou si la base porte déjà des prix de 2026-11 ou un brouillon.
  verifierBaseIntacte();
  // La préparation globale a remis l'analyste à zéro : aucun marché suivi, préférence désactivée (valeur par défaut).
  const id = compteAnalyste();
  expect(sql(`SELECT count(*) FROM favoris WHERE compte_id = ${id}`)).toBe("0");
  expect(sql(`SELECT notifications_publication FROM comptes WHERE id = ${id}`)).toBe("f");
  notificationsAvant = sql("SELECT count(*) FROM notifications");
  sauvegarderBase(SAUVEGARDE);
  sauvegardeFaite = true;
  tablesAvant = compterTablesControlees();
  reunionsAvant = await lireReunions(browser);
  dernierTravailAvant = dernierTravail();
  fabriquerFichier(FICHIER);
  dejaRecus = new Set((await messagesAnalyste(request)).map((m) => m.ID));
});

test.afterAll(async ({ browser }) => {
  // Seule la sauvegarde écrite par cette exécution est restaurée (une plus ancienne n'est jamais touchée).
  if (!sauvegardeFaite) return;
  await attendreFinDesEnvois();
  restaurerBase(SAUVEGARDE, dernierTravailAvant);
  expect(compterTablesControlees(), "journal d'audit, publications et comptes identiques").toEqual(tablesAvant);
  const id = compteAnalyste();
  expect(sql(`SELECT count(*) FROM prix WHERE mois = '${MOIS_NOUVEAU}'`)).toBe("0");
  expect(sql("SELECT count(*) FROM notifications"), "aucune ligne d'envoi de la publication de test").toBe(notificationsAvant);
  expect(sql(`SELECT count(*) FROM favoris WHERE compte_id = ${id}`), "marchés suivis de l'analyste retirés").toBe("0");
  expect(sql(`SELECT notifications_publication FROM comptes WHERE id = ${id}`), "préférence de nouveau désactivée").toBe("f");
  expect(await lireReunions(browser), "réunions identiques avant et après le test").toBe(reunionsAvant);
  rmSync(SAUVEGARDE);
  rmSync(FICHIER, { force: true });
});

test("suivre deux marchés depuis leur fiche, les retrouver partout, activer la préférence", async ({ browser }) => {
  const analyste = await browser.newContext({ storageState: ETAT_SESSION });
  const page = await analyste.newPage();

  // Fiche : le libellé du bouton dit l'action (pas d'aria-pressed, décision de la tâche 3) et survit au rechargement.
  for (const { id, nom } of SUIVIS) {
    await page.goto(`/marches/${id}`);
    await expect(page.getByRole("heading", { level: 1, name: nom })).toBeVisible();
    const suivre = page.getByRole("button", { name: "Suivre ce marché", exact: true });
    await expect(suivre).not.toHaveAttribute("aria-pressed");
    await suivre.click();
    const neplus = page.getByRole("button", { name: "Ne plus suivre ce marché", exact: true });
    await expect(neplus).toBeVisible();
    await expect(neplus).not.toHaveAttribute("aria-pressed");
    await expect(neplus).toHaveAttribute("aria-busy", "false");
    await page.reload();
    await expect(page.getByRole("button", { name: "Ne plus suivre ce marché", exact: true })).toBeVisible();
  }

  // Mon compte : section « Notifications et marchés suivis », les deux marchés y sont, avec un lien vers leur fiche.
  await page.goto("/compte");
  const section = page.locator("section#notifications");
  await expect(section.getByRole("heading", { level: 2, name: "Notifications et marchés suivis" })).toBeVisible();
  const liste = section.getByRole("list", { name: "Marchés suivis" });
  await expect(liste.getByRole("listitem")).toHaveCount(SUIVIS.length);
  for (const { id, nom } of SUIVIS) {
    await expect(liste.getByRole("link", { name: nom, exact: true })).toHaveAttribute("href", `/marches/${id}`);
  }

  // Liste filtrée sur les marchés suivis : 2 marchés × 3 céréales, rien d'autre.
  const reunion = await moisReunionParDefaut(analyste);
  await page.goto(`/marches?reunion=${reunion}&suivis=1`);
  await expect(page.getByRole("checkbox", { name: "Seulement mes marchés suivis" })).toBeChecked();
  await expect(page.getByRole("status").filter({ hasText: /prévisions? affichées? sur/ })).toHaveText(/^6 prévisions affichées sur \d+$/);
  const noms = (await page.locator("table tbody th[scope=row] a").allTextContents()).map((t) => t.trim());
  expect(noms.sort()).toEqual(["Boromo", "Boromo", "Boromo", "Kaya", "Kaya", "Kaya"]);

  // Accueil : la carte « Vos marchés suivis » mène à la liste filtrée et invite à activer la préférence.
  await page.goto(`/?reunion=${reunion}`);
  const carte = page.getByRole("region", { name: "Vos marchés suivis" });
  await expect(carte).toContainText(/sur vos 2 marchés suivis/);
  await expect(carte.getByRole("link", { name: "Voir vos marchés suivis dans la liste" })).toHaveAttribute("href", /suivis=1/);
  await carte.getByRole("link", { name: "Recevoir un courriel à chaque publication" }).click();
  await expect(page).toHaveURL(/\/compte#notifications$/);

  // Préférence désactivée par défaut ; la cocher l'active (confirmation annoncée, GET /moi vrai).
  const caseNotif = page.getByRole("checkbox", { name: "Recevoir un courriel à chaque nouvelle publication" });
  await expect(caseNotif).not.toBeChecked();
  expect(await preferenceNotifications(analyste)).toBe(false);
  await caseNotif.check();
  await expect(page.getByRole("status").filter({ hasText: "Vous recevrez un courriel à chaque publication" })).toBeVisible();
  expect(await preferenceNotifications(analyste)).toBe(true);
  // Preuve du consentement : date de l'activation enregistrée (loi n° 037-2026/ALP).
  expect(sql(`SELECT notifications_activees_le IS NOT NULL FROM comptes WHERE id = ${compteAnalyste()}`)).toBe("t");
  await page.goto("/");
  await expect(page.getByRole("link", { name: "Recevoir un courriel à chaque publication" })).toHaveCount(0);

  await analyste.close();
});

test("publication : courriel reçu, lien ouvert sans effet, désabonnement au clic, envoi compté", async ({ browser }) => {
  const admin = await browser.newContext({ storageState: ETAT_SESSION_ADMIN });
  const analyste = await browser.newContext({ storageState: ETAT_SESSION });
  const pageAdmin = await admin.newPage();

  await preparerJusquALaRelecture(pageAdmin, FICHIER);
  await publierLeBrouillon(pageAdmin);

  // Courriel de la publication pour l'analyste (envoyé en tâche de fond après la validation).
  let nouveau: MessageMailpit | undefined;
  await expect
    .poll(
      async () => {
        nouveau = (await messagesAnalyste(analyste.request)).find((m) => !dejaRecus.has(m.ID));
        return nouveau !== undefined;
      },
      { timeout: 60_000, message: `courriel « ${SUJET} » pour ${COURRIEL} attendu dans Mailpit` },
    )
    .toBe(true);
  const detail = await analyste.request.get(`${MAILPIT}/api/v1/message/${nouveau!.ID}`);
  const texte = ((await detail.json()) as { Text: string }).Text;

  expect(nouveau!.Subject).toBe(SUJET);
  expect(texte).toContain("Bonjour Compte e2e,");
  expect(texte).toContain("risque");
  // Même règle d'alerte que la page : autant de lignes de risque que de lignes en alerte sur les marchés suivis.
  const grille = (await (await analyste.request.get(`${ORIGINE}/api/v1/reunions/${REUNION}`)).json()) as {
    lignes: { market_id: number; alerte: boolean }[];
  };
  const ids = new Set(SUIVIS.map((m) => m.id));
  const risques = grille.lignes.filter((l) => l.alerte && ids.has(l.market_id)).length;
  if (risques === 0) {
    expect(texte).toContain("Aucun risque de hausse sur vos 2 marchés suivis.");
  } else {
    expect(texte).toContain(`${risques} ${risques > 1 ? "risques" : "risque"} de hausse sur vos 2 marchés suivis${NBSP}:`);
    expect(texte.split("\n").filter((l) => /^- (Boromo|Kaya) \(/.test(l))).toHaveLength(risques);
  }
  expect(texte).toContain(`${ORIGINE}/?reunion=${REUNION}`);
  expect(texte).toContain("L'outil éclaire la décision, il ne la prend pas.");
  expect(texte).toContain(`Données${NBSP}: PAM (WFP), licence CC BY-IGO`);
  const lien = texte.match(/(http:\/\/\S+\/desabonnement\?jeton=[A-Za-z0-9_-]+)/)?.[1];
  expect(lien, "lien de désabonnement dans le courriel").toBeTruthy();

  // Ouverture du lien sans session et sans clic : page publique (pas de renvoi vers /connexion), rien ne change.
  const visiteur = await browser.newContext({ storageState: { cookies: [], origins: [] } });
  const pageLien = await visiteur.newPage();
  // Toute requête POST vers la route de désabonnement est notée : aucune ne doit partir avant le clic.
  const envois: string[] = [];
  pageLien.on("request", (r) => {
    if (r.method() === "POST" && r.url().includes("/notifications/desabonnement")) envois.push(r.url());
  });
  await pageLien.goto(lien!);
  await expect(pageLien.getByRole("heading", { level: 1, name: "Ne plus recevoir les courriels de publication" })).toBeVisible();
  expect(new URL(pageLien.url()).pathname).toBe("/desabonnement");
  await pageLien.waitForLoadState("networkidle");
  expect(envois, "aucun POST de désabonnement à l'ouverture du lien").toEqual([]);
  expect(await preferenceNotifications(analyste), "ouvrir le lien ne désabonne pas").toBe(true);

  // Le clic désabonne.
  await pageLien.getByRole("button", { name: "Ne plus recevoir ces courriels" }).click();
  await expect(pageLien.getByText("Désabonnement enregistré")).toBeVisible();
  await expect(pageLien.getByText("Vous ne recevrez plus de courriel à chaque publication.")).toBeVisible();
  expect(new URL(pageLien.url()).search, "jeton retiré de l'adresse").toBe("");
  expect(await preferenceNotifications(analyste), "désabonné après le clic").toBe(false);
  expect(sql(`SELECT notifications_activees_le IS NULL FROM comptes WHERE id = ${compteAnalyste()}`), "date du consentement effacée").toBe("t");
  expect(envois, "un seul POST de désabonnement, au clic").toHaveLength(1);

  // Vue d'ensemble de l'administration : au moins un courriel envoyé pour la dernière publication.
  const apercu = (await (await admin.request.get(`${ORIGINE}/api/v1/admin/apercu`)).json()) as {
    notifications_derniere_publication: { envoyees: number } | null;
  };
  expect(apercu.notifications_derniere_publication?.envoyees ?? 0).toBeGreaterThanOrEqual(1);
  await pageAdmin.goto("/admin");
  const carte = pageAdmin.getByRole("region", { name: "Courriels de la dernière publication" });
  await expect(carte).toContainText(new RegExp(`Envoyés${NBSP}:\\s*[1-9]`));

  await visiteur.close();
  await admin.close();
  await analyste.close();
});
