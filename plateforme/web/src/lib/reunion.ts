/** Aides pures sur le mois de réunion (paramètre d'URL `?reunion=AAAA-MM`). */

const FORMAT_MOIS = /^\d{4}-(0[1-9]|1[0-2])$/;

export function reunionValide(valeur: string | null | undefined): valeur is string {
  return typeof valeur === "string" && FORMAT_MOIS.test(valeur);
}

/** Mois courant (UTC) au format AAAA-MM. */
function moisDe(date: Date): string {
  return `${date.getUTCFullYear()}-${String(date.getUTCMonth() + 1).padStart(2, "0")}`;
}

/**
 * Réunion affichée sans paramètre : le mois courant s'il a une publication, sinon la plus récente
 * (`mois` est trié du plus récent au plus ancien, comme `GET /reunions`).
 */
export function moisParDefaut(mois: readonly string[], maintenant: Date): string | null {
  if (mois.length === 0) return null;
  const courant = moisDe(maintenant);
  return mois.includes(courant) ? courant : mois[0];
}

export type LigneTri = {
  variation_pct: number | null;
  alerte: boolean;
};

/** Risque de hausse d'abord, puis variation décroissante ; les lignes sans prévision à la fin. */
export function trierASurveiller<T extends LigneTri>(lignes: readonly T[]): T[] {
  return [...lignes].sort((a, b) => {
    if (a.alerte !== b.alerte) return a.alerte ? -1 : 1;
    if (a.variation_pct === null && b.variation_pct === null) return 0;
    if (a.variation_pct === null) return 1;
    if (b.variation_pct === null) return -1;
    return b.variation_pct - a.variation_pct;
  });
}

/** Ajoute `?reunion=` (et conserve le reste de la requête) à un chemin interne. */
export function avecReunion(chemin: string, reunion: string | null | undefined): string {
  if (!reunionValide(reunion)) return chemin;
  return `${chemin}${chemin.includes("?") ? "&" : "?"}reunion=${reunion}`;
}
