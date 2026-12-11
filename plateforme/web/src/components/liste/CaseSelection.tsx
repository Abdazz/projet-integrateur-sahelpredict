"use client";

/**
 * Case « Ma sélection » d'une ligne. Le basculement est optimiste (voir `TableauPrevisions`) ;
 * l'étiquette accessible nomme le marché et la céréale, et change avec l'état.
 */
export function CaseSelection({
  marche,
  cereale,
  cochee,
  occupee,
  onBasculer,
}: {
  marche: string;
  cereale: string;
  cochee: boolean;
  occupee: boolean;
  onBasculer: () => void;
}) {
  return (
    <input
      type="checkbox"
      checked={cochee}
      aria-busy={occupee}
      aria-label={`${cochee ? "Retirer" : "Ajouter"} ${marche} ${cereale} ${cochee ? "de" : "à"} ma sélection`}
      onChange={onBasculer}
      className={`size-5 accent-marque transition-opacity ${occupee ? "cursor-progress opacity-50" : "cursor-pointer"}`}
    />
  );
}
