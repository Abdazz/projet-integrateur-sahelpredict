"use client";

import { TriangleAlert } from "lucide-react";
import { useId, useState } from "react";
import type { components } from "@/lib/api/types";
import { texteQualite } from "@/lib/liste";

/**
 * Pictogramme de qualité des données, seulement s'il y a des valeurs figées ou suspectes.
 * L'info-bulle s'ouvre au survol et au focus, se ferme avec Échap (WCAG 1.4.13) et reste lisible
 * sans la souris : le texte est aussi rattaché au bouton par aria-describedby.
 * Sans anomalie : rien de visible, seulement « aucune anomalie » pour les lecteurs d'écran.
 */
export function IndicateurQualite({ qualite, className = "" }: { qualite: components["schemas"]["Qualite"]; className?: string }) {
  const id = useId();
  const [ouverte, setOuverte] = useState(false);
  const texte = texteQualite(qualite);
  if (texte === null) return <span className="sr-only">aucune anomalie</span>;

  return (
    <span className={`relative inline-flex ${className}`}>
      <button
        type="button"
        aria-label="Qualité des données : anomalies détectées"
        aria-describedby={id}
        onMouseEnter={() => setOuverte(true)}
        onMouseLeave={() => setOuverte(false)}
        onFocus={() => setOuverte(true)}
        onBlur={() => setOuverte(false)}
        onKeyDown={(e) => {
          if (e.key === "Escape") setOuverte(false);
        }}
        className="inline-flex size-8 items-center justify-center rounded-md text-texte-doux hover:bg-surface hover:text-texte focus-visible:outline-2 focus-visible:outline-offset-1 focus-visible:outline-marque"
      >
        <TriangleAlert aria-hidden="true" className="size-4" />
      </button>
      <span
        id={id}
        role="tooltip"
        data-ouverte={ouverte}
        className={`pointer-events-none absolute right-0 bottom-full z-20 mb-1 w-56 rounded-md border border-bordure-forte bg-fond px-3 py-2 text-left text-sm font-normal text-texte shadow-md ${ouverte ? "block" : "sr-only"}`}
      >
        {texte}
      </span>
    </span>
  );
}
