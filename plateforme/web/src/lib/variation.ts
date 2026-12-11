export type ClasseVariation = "baisse" | "stable" | "hausse" | "alerte" | "aucune";

/** Seuil (en %) en dessous duquel une variation est dite stable. */
const SEUIL_STABLE = 2;

/**
 * Classe de couleur (jetons `donnee-*`). Elle ne pilote que la couleur : le sens
 * est toujours doublé par `sensVariation` et par le pourcentage.
 */
export function classeVariation(
  variationPct: number | null,
  alerte: boolean | null,
): ClasseVariation {
  if (alerte) return "alerte";
  if (variationPct === null) return "aucune";
  if (variationPct > SEUIL_STABLE) return "hausse";
  if (variationPct < -SEUIL_STABLE) return "baisse";
  return "stable";
}

/** Flèche qui suit le signe de la variation, jamais l'alerte (même règle que l'export PDF). */
export function sensVariation(
  variationPct: number | null,
): "▲" | "▼" | "●" | null {
  if (variationPct === null) return null;
  if (variationPct > SEUIL_STABLE) return "▲";
  if (variationPct < -SEUIL_STABLE) return "▼";
  return "●";
}
