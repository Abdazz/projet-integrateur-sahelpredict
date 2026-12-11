import { Check, CircleDashed, TriangleAlert, X, type LucideIcon } from "lucide-react";
import { cn } from "@/lib/utils";

type Style = { icone: LucideIcon; glyphe: string; classes: string };

/**
 * Niveaux de contrôle (ok, attention, bloquant) et statuts d'indicateur (ok, attention, alerte) :
 * couleurs de l'échelle des données (stable, hausse, alerte), jamais la marque. L'information est
 * toujours doublée d'une icône et du libellé de l'API ; contour quand la couleur est sous 3:1 sur le fond
 * (gris clair et sable).
 */
const STYLES: Record<"ok" | "attention" | "bloquant" | "indisponible", Style> = {
  ok: {
    icone: Check,
    glyphe: "✓",
    classes: "border border-bordure-forte bg-donnee-stable text-texte",
  },
  attention: {
    icone: TriangleAlert,
    glyphe: "⚠",
    classes: "border border-bordure-forte bg-donnee-hausse text-texte dark:text-fond",
  },
  // Indicateur pas encore mesurable : ni conforme ni en alerte, gris de l'échelle des données avec contour en pointillés.
  indisponible: {
    icone: CircleDashed,
    glyphe: "…",
    classes: "border border-dashed border-bordure-forte bg-donnee-stable text-texte",
  },
  bloquant: {
    icone: X,
    glyphe: "✕",
    classes: "border border-transparent bg-donnee-alerte text-white dark:text-fond",
  },
};

function style(niveau: string): Style {
  if (niveau === "ok") return STYLES.ok;
  if (niveau === "indisponible") return STYLES.indisponible;
  if (niveau === "bloquant" || niveau === "alerte") return STYLES.bloquant;
  // « attention », et par prudence tout niveau inconnu : à examiner plutôt que conforme.
  return STYLES.attention;
}

/** Pastille de niveau : icône (✓, ⚠, ✕) et libellé fourni par l'API, jamais réécrit. */
export function BadgeNiveau({ niveau, libelle, className }: { niveau: string; libelle: string; className?: string }) {
  const { icone: Icone, glyphe, classes } = style(niveau);
  return (
    <span
      data-niveau={niveau}
      className={cn("inline-flex items-center gap-1.5 rounded-md px-2 py-1 text-sm font-bold whitespace-nowrap", classes, className)}
    >
      <Icone aria-hidden="true" data-icone={glyphe} className="size-4 shrink-0" strokeWidth={2.5} />
      <span>{libelle}</span>
    </span>
  );
}
