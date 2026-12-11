/** Paramètres d'adresse du journal d'audit : lecture validée et reconstruction de l'adresse. */

/** Borne de `page` : au-delà, l'API répondrait 422. */
const PAGE_MAX = 10_000;

export type ParametresJournal = { action?: string; du?: string; au?: string; acteur?: string; page: number };

/** Date « AAAA-MM-JJ » existante dans le calendrier, sinon `undefined`. */
function dateValide(brut: string | null): string | undefined {
  if (!brut || !/^\d{4}-\d{2}-\d{2}$/.test(brut)) return undefined;
  const d = new Date(`${brut}T00:00:00Z`);
  return !Number.isNaN(d.getTime()) && d.toISOString().slice(0, 10) === brut ? brut : undefined;
}

/**
 * Paramètres du journal depuis l'adresse (valeurs invalides ignorées, page entière d'au moins 1).
 * Le code d'action n'est vérifié que par sa forme : la liste des actions vient de l'API, qui refuse un code inconnu.
 */
export function parametresJournal(params: URLSearchParams): ParametresJournal {
  const action = params.get("action")?.trim() ?? "";
  const acteur = (params.get("acteur") ?? "").trim().slice(0, 200);
  const n = Number.parseInt(params.get("page") ?? "", 10);
  const resultat: ParametresJournal = { page: Number.isInteger(n) && n >= 1 ? Math.min(n, PAGE_MAX) : 1 };
  if (/^[a-z_]{1,40}$/.test(action)) resultat.action = action;
  const du = dateValide(params.get("du"));
  const au = dateValide(params.get("au"));
  if (du) resultat.du = du;
  if (au) resultat.au = au;
  if (acteur) resultat.acteur = acteur;
  return resultat;
}

/** Adresse de la page pour des paramètres donnés (page 1 omise). */
export function adresseJournal(p: ParametresJournal): string {
  const q = new URLSearchParams();
  if (p.action) q.set("action", p.action);
  if (p.du) q.set("du", p.du);
  if (p.au) q.set("au", p.au);
  if (p.acteur) q.set("acteur", p.acteur);
  if (p.page > 1) q.set("page", String(p.page));
  const s = q.toString();
  return s ? `/admin/journal?${s}` : "/admin/journal";
}

const CLES: Record<string, string> = {
  courriel: "Courriel saisi",
  motif: "Motif",
  origine: "Origine",
  creation: "Création",
  role: "Rôle",
  avant: "Rôle avant",
  apres: "Rôle après",
  mois_origine: "Mois d'origine",
  acquittement: "Contrôles pris en connaissance",
  prix_nouveaux: "Prix nouveaux",
  prix_revises: "Prix révisés",
  source: "Source",
};

const VALEURS: Record<string, Record<string, string>> = {
  motif: { identifiants: "identifiants incorrects", en_attente: "compte en attente", inactif: "compte inactif" },
  origine: { ligne_de_commande: "ligne de commande" },
  role: { utilisateur: "utilisateur", administrateur: "administrateur" },
  avant: { utilisateur: "utilisateur", administrateur: "administrateur" },
  apres: { utilisateur: "utilisateur", administrateur: "administrateur" },
};

function valeurLisible(cle: string, v: unknown): string {
  if (typeof v === "boolean") return v ? "oui" : "non";
  if (v === null || v === undefined) return "aucune";
  if (typeof v === "string") return VALEURS[cle]?.[v] ?? v;
  if (typeof v === "number") return String(v);
  return JSON.stringify(v);
}

/** Détails d'une entrée en paires « libellé : valeur » (clé inconnue affichée telle quelle), dans l'ordre reçu. */
export function detailsLisibles(details: Record<string, unknown>): { cle: string; libelle: string; valeur: string }[] {
  return Object.entries(details).map(([cle, v]) => ({ cle, libelle: CLES[cle] ?? cle, valeur: valeurLisible(cle, v) }));
}
