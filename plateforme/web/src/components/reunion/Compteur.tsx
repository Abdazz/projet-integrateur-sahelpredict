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
 * Nombre qui monte de 0 à sa valeur quand il entre dans la fenêtre (700 ms). La valeur affichée vaut
 * toujours `valeur` tant qu'aucune animation ne tourne : rendu serveur, mouvement réduit, hors écran,
 * changement de réunion. Les lecteurs d'écran reçoivent la valeur finale (ou `libelleLecteur`).
 */
export function Compteur({
  valeur,
  format,
  libelleLecteur,
  className,
}: {
  valeur: number;
  format: FormatCompteur;
  libelleLecteur?: string;
  className?: string;
}) {
  const formater = FORMATS[format];
  // Valeur en cours d'animation, liée à la `valeur` qu'elle anime : si `valeur` change, elle est ignorée.
  const [anim, setAnim] = useState<{ pour: number; courant: number } | null>(null);
  const racine = useRef<HTMLSpanElement>(null);

  useEffect(() => {
    const reduit = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    const element = racine.current;
    if (reduit || !element || typeof IntersectionObserver === "undefined") return;

    let image = 0;
    const observateur = new IntersectionObserver(([entree]) => {
      if (!entree?.isIntersecting) return;
      observateur.disconnect();
      const debut = performance.now();
      const pas = (maintenant: number) => {
        const t = Math.min(1, (maintenant - debut) / DUREE_MS);
        setAnim(t < 1 ? { pour: valeur, courant: valeur * (1 - Math.pow(1 - t, 3)) } : null);
        if (t < 1) image = requestAnimationFrame(pas);
      };
      image = requestAnimationFrame(pas);
    });
    observateur.observe(element);
    return () => {
      observateur.disconnect();
      cancelAnimationFrame(image);
    };
  }, [valeur]);

  const affichee = anim && anim.pour === valeur ? anim.courant : valeur;

  return (
    <span ref={racine} className={className}>
      <span aria-hidden="true">{formater(affichee)}</span>
      <span className="sr-only">{libelleLecteur ?? formater(valeur)}</span>
    </span>
  );
}
