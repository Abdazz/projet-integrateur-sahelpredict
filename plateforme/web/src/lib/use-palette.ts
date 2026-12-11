"use client";

import { useEffect, useState } from "react";

/** Jetons de couleur lus sur <html> (variables CSS de la marque). */
const JETONS = ["marque", "ocre", "texte", "texte-doux", "fond", "bordure", "bordure-forte", "donnee-stable", "donnee-baisse"] as const;
export type Palette = Record<(typeof JETONS)[number], string>;

/** Valeurs du mode clair, utilisées au rendu serveur et avant la première lecture. */
const CLAIRE: Palette = {
  marque: "#2e3a87",
  ocre: "#d08a1e",
  texte: "#1b1f33",
  "texte-doux": "#4a5068",
  fond: "#ffffff",
  bordure: "#d5d8e6",
  "bordure-forte": "#8c91a8",
  "donnee-stable": "#c9ced2",
  "donnee-baisse": "#8a949b",
};

function lire(): Palette {
  const style = getComputedStyle(document.documentElement);
  return Object.fromEntries(
    JETONS.map((j) => [j, style.getPropertyValue(`--${j}`).trim() || CLAIRE[j]]),
  ) as Palette;
}

/**
 * Couleurs de la marque relues à chaque changement de thème (la classe `dark` de <html> change,
 * les variables CSS avec elle) : un graphique en SVG ne suit pas les variables tout seul quand
 * les couleurs sont calculées en JavaScript.
 */
export function usePalette(): Palette {
  const [palette, setPalette] = useState<Palette>(CLAIRE);
  useEffect(() => {
    const maj = () => setPalette(lire());
    maj();
    const observateur = new MutationObserver(maj);
    observateur.observe(document.documentElement, { attributes: true, attributeFilter: ["class"] });
    return () => observateur.disconnect();
  }, []);
  return palette;
}
