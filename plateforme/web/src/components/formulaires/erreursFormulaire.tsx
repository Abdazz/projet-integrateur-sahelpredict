"use client";

import { useEffect, type RefObject } from "react";

/**
 * Donne le focus au premier champ invalide APRÈS la mise à jour du DOM : l'erreur et aria-invalid
 * sont alors présents, et le lecteur d'écran annonce le champ avec son erreur.
 * `tentative` augmente à chaque envoi refusé ; l'effet ne s'exécute qu'à ce moment.
 */
export function useFocusPremiereErreur(
  formulaire: RefObject<HTMLFormElement | null>,
  tentative: number,
): void {
  useEffect(() => {
    if (tentative === 0) return;
    formulaire.current?.querySelector<HTMLElement>('[aria-invalid="true"]')?.focus();
  }, [formulaire, tentative]);
}

/** Zone vocale polie (une par formulaire) : « N champ(s) à corriger », lue sans déplacer le focus. */
export function AnnonceErreurs({ nombre }: { nombre: number }) {
  const texte =
    nombre === 0 ? "" : nombre === 1 ? "1 champ à corriger" : `${nombre} champs à corriger`;
  return (
    <p role="status" aria-live="polite" aria-atomic="true" className="sr-only">
      {texte}
    </p>
  );
}
