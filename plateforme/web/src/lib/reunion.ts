/** Aides pures sur le mois de réunion (paramètre d'URL `?reunion=AAAA-MM`). */

import { formatMois } from "@/lib/format";

const FORMAT_MOIS = /^\d{4}-(0[1-9]|1[0-2])$/;

export function reunionValide(valeur: string | null | undefined): valeur is string {
  return typeof valeur === "string" && FORMAT_MOIS.test(valeur);
}

/** Mois courant au format AAAA-MM, en UTC (Africa/Ouagadougou = UTC, sans heure d'été). */
export function moisCourant(date: Date): string {
  return `${date.getUTCFullYear()}-${String(date.getUTCMonth() + 1).padStart(2, "0")}`;
}

/**
 * Réunion affichée sans paramètre : le mois courant dès que l'API le sert (`courantDisponible` :
 * réponse 200, qu'il soit publié ou en « données trop anciennes »), sinon la plus récente publiée
 * (`publiees` est trié du plus récent au plus ancien, comme `GET /reunions`).
 */
export function moisParDefaut(
  publiees: readonly string[],
  maintenant: Date,
  courantDisponible: boolean,
): string | null {
  if (courantDisponible) return moisCourant(maintenant);
  return publiees[0] ?? null;
}

export type OptionReunion = { valeur: string; libelle: string };

/**
 * Choix du sélecteur de réunion : le mois courant d'abord (s'il est servi par l'API), étiqueté
 * « (mois en cours) », puis toutes les réunions publiées.
 */
export function optionsReunion(publiees: readonly string[], courant: string | null): OptionReunion[] {
  const options: OptionReunion[] = courant ? [{ valeur: courant, libelle: `${formatMois(courant)} (mois en cours)` }] : [];
  for (const m of publiees) {
    if (m !== courant) options.push({ valeur: m, libelle: formatMois(m) });
  }
  return options;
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

/** Seuil (en %) au-dessus duquel une prévision est une hausse notable (même seuil que `sensVariation`). */
const SEUIL_HAUSSE_NOTABLE = 2;

/**
 * Phrase d'introduction de « À surveiller », déduite des lignes réellement affichées :
 * jamais « hausses » pour des lignes qui baissent.
 */
export function introASurveiller(
  alertes: number,
  affichees: readonly { variation_pct: number | null }[],
): string {
  const n = affichees.length;
  if (alertes === 0) {
    const notable = affichees.some(
      (l) => l.variation_pct !== null && l.variation_pct > SEUIL_HAUSSE_NOTABLE,
    );
    return `Aucun risque de hausse ce mois-ci. Voici les ${n} prévisions les plus élevées${
      notable ? "" : " (aucune hausse notable)"
    }.`;
  }
  const nombre = alertes === 1 ? "1 risque de hausse" : `${alertes} risques de hausse`;
  return alertes > n
    ? `${nombre}\u00a0; voici les ${n} plus marqués.`
    : `${nombre}, puis les prévisions les plus élevées.`;
}
