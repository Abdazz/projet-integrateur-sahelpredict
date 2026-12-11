/** Espace insécable avant « % » et espace fine insécable pour les milliers (typographie française). */
const ESPACE_INSECABLE = " ";

const MOIS = [
  "janvier",
  "février",
  "mars",
  "avril",
  "mai",
  "juin",
  "juillet",
  "août",
  "septembre",
  "octobre",
  "novembre",
  "décembre",
];

/** Nombre en notation française : virgule décimale, espace fine insécable (U+202F) pour les milliers. */
export function formatNombre(n: number, decimales = 1): string {
  return new Intl.NumberFormat("fr-FR", {
    minimumFractionDigits: decimales,
    maximumFractionDigits: decimales,
    useGrouping: true,
  })
    .format(n)
    .replace(/[  ]/g, " ");
}

/** Variation en pourcentage avec signe explicite : « +12,3 % », « -3,0 % », « 0,0 % ». */
export function formatPct(p: number): string {
  const texte = formatNombre(Math.abs(p), 1);
  const nul = Number(texte.replace(/ /g, "").replace(",", ".")) === 0;
  const signe = nul ? "" : p > 0 ? "+" : "-";
  return `${signe}${texte}${ESPACE_INSECABLE}%`;
}

/** « 2026-12 » devient « décembre 2026 ». */
export function formatMois(m: `${number}-${number}` | string): string {
  const correspondance = /^(\d{4})-(0[1-9]|1[0-2])$/.exec(m);
  if (!correspondance) {
    throw new Error(`Mois invalide : « ${m} » (format attendu AAAA-MM)`);
  }
  return `${MOIS[Number(correspondance[2]) - 1]} ${correspondance[1]}`;
}

/**
 * Instant ISO 8601 de l'API en « 11 décembre 2026 à 14 h 05 », à l'heure de Ouagadougou (UTC toute
 * l'année) : espaces insécables autour du « h ».
 */
export function formatDateHeure(iso: string): string {
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) {
    throw new Error(`Date invalide\u00a0: «\u00a0${iso}\u00a0»`);
  }
  const minutes = String(d.getUTCMinutes()).padStart(2, "0");
  return `${d.getUTCDate()} ${MOIS[d.getUTCMonth()]} ${d.getUTCFullYear()} à ${d.getUTCHours()}${ESPACE_INSECABLE}h${ESPACE_INSECABLE}${minutes}`;
}
