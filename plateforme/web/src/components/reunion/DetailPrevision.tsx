import type { components } from "@/lib/api/types";
import { formatNombre } from "@/lib/format";

type Ligne = components["schemas"]["LignePrevision"];

const prix = (n: number) => formatNombre(n, 0);

/**
 * Détail d'une prévision : valeur, intervalle à 80 % et valeur de l'autre méthode.
 * Partagé par la liste « À surveiller » et l'info-bulle de la carte (mêmes mots dans les deux).
 */
export function DetailPrevision({ ligne }: { ligne: Ligne }) {
  if (ligne.prevision === null) {
    return <span>{ligne.motif_absence ?? "Prévision indisponible"}</span>;
  }
  const intervalle =
    ligne.borne_basse !== null && ligne.borne_haute !== null
      ? ` (intervalle à 80 % : ${prix(ligne.borne_basse)} à ${prix(ligne.borne_haute)})`
      : "";
  const autre =
    ligne.reference !== null
      ? `, autre méthode (${ligne.libelle_reference}) : ${prix(ligne.reference)}`
      : "";
  return (
    <span>
      Prévu {prix(ligne.prevision)} FCFA/kg{intervalle}
      {autre}
    </span>
  );
}

/** Étiquette affichée, en mode « reference », sur chaque prévision : la valeur montrée est la règle de référence. */
export function EtiquetteReference({ className = "" }: { className?: string }) {
  return (
    <span
      className={`inline-block rounded border border-bordure-forte px-1.5 py-0.5 align-middle text-xs font-normal text-texte-doux ${className}`}
    >
      règle de référence
    </span>
  );
}
