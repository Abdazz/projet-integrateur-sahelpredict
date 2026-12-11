import type { Palette } from "@/lib/use-palette";
import type { PointGraphique } from "@/lib/serie";

/** Rayon du cercle de prévision et demi-côté du losange de référence (plus grand, dessiné dessous). */
export const RAYON_PREVISION = 7;
export const COTE_REFERENCE = 14;

type Props = { cx?: number; cy?: number; payload?: PointGraphique; index?: number };

/** Prix figé : cercle creux ; prix suspect : carré creux (le suspect prime sur le figé). */
export function MarqueCourbe(c: Palette, { cx, cy, payload, index }: Props) {
  if (cx === undefined || cy === undefined || !payload || payload.prix === null) return <g key={index} />;
  if (payload.suspect) {
    return <rect key={index} data-marque="suspect" x={cx - 4} y={cy - 4} width={8} height={8} fill={c.fond} stroke={c.marque} strokeWidth={2} />;
  }
  if (payload.fige) {
    return <circle key={index} data-marque="fige" cx={cx} cy={cy} r={4} fill={c.fond} stroke={c.marque} strokeWidth={2} />;
  }
  return <g key={index} />;
}

/** Prévision : cercle ocre cerclé de texte, exactement au mois cible, dessiné par-dessus la référence. */
export function MarquePrevision(c: Palette, { cx, cy, payload, index }: Props) {
  if (cx === undefined || cy === undefined || !payload || payload.prevision === null) return <g key={index} />;
  return <circle key={index} data-marque="prevision" cx={cx} cy={cy} r={RAYON_PREVISION} fill={c.ocre} stroke={c.texte} strokeWidth={2} />;
}

/** Autre méthode : grand losange gris cerclé, exactement au mois cible, dessiné sous la prévision. */
export function MarqueReference(c: Palette, { cx, cy, payload, index }: Props) {
  if (cx === undefined || cy === undefined || !payload || payload.reference === null) return <g key={index} />;
  return (
    <rect
      key={index}
      data-marque="reference"
      x={cx - COTE_REFERENCE / 2}
      y={cy - COTE_REFERENCE / 2}
      width={COTE_REFERENCE}
      height={COTE_REFERENCE}
      transform={`rotate(45 ${cx} ${cy})`}
      fill={c["donnee-stable"]}
      stroke={c.texte}
      strokeWidth={2}
    />
  );
}
