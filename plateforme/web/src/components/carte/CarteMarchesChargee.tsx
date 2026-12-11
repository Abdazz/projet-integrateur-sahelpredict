"use client";

import dynamic from "next/dynamic";

/**
 * MapLibre n'est chargé qu'au navigateur (aucun rendu serveur) et dans un chunk à part :
 * l'accueil ne le télécharge qu'après son affichage.
 */
export const CarteMarchesChargee = dynamic(() => import("./CarteMarches"), {
  ssr: false,
  loading: () => (
    <div
      aria-hidden="true"
      className="size-full min-h-[inherit] animate-pulse rounded-lg border border-bordure bg-surface motion-reduce:animate-none"
    />
  ),
});
