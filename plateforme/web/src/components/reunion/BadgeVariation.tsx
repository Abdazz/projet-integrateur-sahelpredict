import { formatNombre, formatPct } from "@/lib/format";
import { classeVariation, sensVariation, type ClasseVariation } from "@/lib/variation";
import { cn } from "@/lib/utils";

const STYLES: Record<ClasseVariation, string> = {
  alerte: "bg-donnee-alerte text-white dark:text-fond",
  hausse: "bg-donnee-hausse text-[#1b1f33] dark:text-[#12141d]",
  baisse: "bg-donnee-baisse text-[#12141d]",
  stable: "bg-donnee-stable text-[#1b1f33] dark:text-texte",
  aucune: "border border-bordure-forte text-texte-doux",
};

function libelleAccessible(
  variationPct: number | null,
  alerte: boolean | null,
  classe: ClasseVariation,
): string {
  if (variationPct === null) return "pas de prévision";
  const valeur = `${formatNombre(Math.abs(variationPct), 1)}\u00a0%`;
  if (classe === "stable") return `variation stable, ${formatPct(variationPct)}`;
  const sens = variationPct > 0 ? "hausse" : "baisse";
  return `${sens} prévue de ${valeur}${alerte ? ", risque de hausse" : ""}`;
}

/**
 * Variation prévue : ▲ ▼ ● (le sens suit le signe, jamais l'alerte), pourcentage et pastille de la
 * couleur de l'échelle des données. Le sens n'est jamais porté par la couleur seule.
 */
export function BadgeVariation({
  variationPct,
  alerte,
  className,
}: {
  variationPct: number | null;
  alerte: boolean | null;
  className?: string;
}) {
  const classe = classeVariation(variationPct, alerte);
  const sens = sensVariation(variationPct);
  return (
    <span
      data-classe={classe}
      className={cn(
        "inline-flex items-center gap-1.5 rounded-md px-2 py-1 text-sm font-bold tabular-nums",
        variationPct === null ? "text-center" : "whitespace-nowrap",
        STYLES[classe],
        className,
      )}
    >
      <span aria-hidden="true" className="inline-flex items-center gap-1.5">
        {sens ? <span className="text-xs">{sens}</span> : null}
        {variationPct === null ? "pas de prévision" : formatPct(variationPct)}
      </span>
      <span className="sr-only">{libelleAccessible(variationPct, alerte, classe)}</span>
    </span>
  );
}
