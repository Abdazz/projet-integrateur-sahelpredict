import { formatNombre } from "@/lib/format";

const NBSP = " ";

/** Horizons proposés par la page de suivi (3 mois : horizon principal, celui du bandeau). */
export const HORIZONS_SUIVI = [3, 4] as const;
export type HorizonSuivi = (typeof HORIZONS_SUIVI)[number];

/** Paramètre d'URL `horizon` : 3 ou 4, sinon 3 (valeur absente, inconnue ou répétée : la première compte). */
export function horizonSuivi(brut: string | string[] | undefined): HorizonSuivi {
  const valeur = Array.isArray(brut) ? brut[0] : brut;
  return valeur === "4" ? 4 : 3;
}

/**
 * Avantage du modèle sur la règle de référence (MAE du modèle moins MAE de la référence, en FCFA/kg) :
 * négatif, le modèle fait mieux. Un écart qui s'arrondit à zéro à une décimale est une égalité.
 */
export function libelleAvantage(avantage: number | null): string {
  if (avantage === null) return "non mesuré";
  const ecart = formatNombre(Math.abs(avantage), 1);
  if (Number(ecart.replace(",", ".")) === 0) return "égalité";
  return `${avantage < 0 ? "le modèle" : "la référence"} fait mieux de ${ecart}${NBSP}FCFA/kg`;
}

/** Part des prix réels dans l'intervalle à 80 %, une décimale : « 75,0 % » ; absente : « non mesurée ». */
export function formatCouverture(pourcentage: number | null): string {
  return pourcentage === null ? "non mesurée" : `${formatNombre(pourcentage, 1)}${NBSP}%`;
}

/** « dont 1 prix révisé », « dont 3 prix révisés » ; `null` quand aucun prix n'a été révisé. */
export function libellePrixRevises(n: number): string | null {
  if (n <= 0) return null;
  return `dont ${n} prix révisé${n > 1 ? "s" : ""}`;
}
