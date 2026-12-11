"use client";

import { useEffect, useRef, useState } from "react";
import { formatNombre, formatPct } from "@/lib/format";

const DUREE_MS = 700;

/** Les fonctions ne traversent pas la frontière serveur/client : on passe le nom du format. */
const FORMATS = {
  entier: (n: number) => formatNombre(Math.round(n), 0),
  pct: formatPct,
} as const;
export type FormatCompteur = keyof typeof FORMATS;

/**
 * Nombre qui monte de 0 à sa valeur à l'apparition (700 ms). Le rendu serveur et les lecteurs d'écran
 * reçoivent toujours la valeur finale ; l'animation est désactivée si `prefers-reduced-motion`.
 */
export function Compteur({
  valeur,
  format,
  className,
}: {
  valeur: number;
  format: FormatCompteur;
  className?: string;
}) {
  const formater = FORMATS[format];
  const [affichee, setAffichee] = useState(valeur);
  const racine = useRef<HTMLSpanElement>(null);

  useEffect(() => {
    const reduit = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    const element = racine.current;
    if (reduit || !element || typeof IntersectionObserver === "undefined") return;

    let image = 0;
    const observateur = new IntersectionObserver(([entree]) => {
      if (!entree.isIntersecting) return;
      observateur.disconnect();
      const debut = performance.now();
      const pas = (maintenant: number) => {
        const t = Math.min(1, (maintenant - debut) / DUREE_MS);
        const doux = 1 - Math.pow(1 - t, 3);
        setAffichee(valeur * doux);
        if (t < 1) image = requestAnimationFrame(pas);
      };
      setAffichee(0);
      image = requestAnimationFrame(pas);
    });
    observateur.observe(element);
    return () => {
      observateur.disconnect();
      cancelAnimationFrame(image);
    };
  }, [valeur]);

  return (
    <span ref={racine} className={className}>
      <span aria-hidden="true">{formater(affichee)}</span>
      <span className="sr-only">{formater(valeur)}</span>
    </span>
  );
}
