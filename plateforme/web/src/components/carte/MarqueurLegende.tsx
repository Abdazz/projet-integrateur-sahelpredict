import { GEOMETRIE, pointsGlyphe, RAYON_DISQUE_GLYPHE } from "@/lib/carte";
import type { ClasseVariation } from "@/lib/variation";

/**
 * Teinte du glyphe (clair ou foncé) sur chaque fond, par thème : doit rester égale au choix de la carte
 * (`glypheClair` sur la couleur de la classe), ce que vérifie un test.
 */
export const GLYPHE_CLAIR: Record<Exclude<ClasseVariation, "aucune">, { clair: boolean; sombre: boolean }> = {
  alerte: { clair: true, sombre: false },
  hausse: { clair: false, sombre: false },
  baisse: { clair: false, sombre: false },
  stable: { clair: false, sombre: true },
};

const TAILLE = 2 * (GEOMETRIE.rayon + GEOMETRIE.anneauEcart + GEOMETRIE.anneauTrait);
const C = TAILLE / 2;
/** Les icônes de la carte sont dessinées sur 48 px puis réduites : même échelle ici. */
const ECHELLE = GEOMETRIE.echelleIcone / 2;

function classeGlyphe(classe: Exclude<ClasseVariation, "aucune">): string {
  const g = GLYPHE_CLAIR[classe];
  return `${g.clair ? "fill-white" : "fill-[#1b1f33]"} ${g.sombre ? "dark:fill-white" : "dark:fill-[#1b1f33]"}`;
}

/**
 * Marqueur de légende : le dessin exact d'un marqueur de la carte (même rayon, même contour foncé,
 * même anneau pour le risque de hausse, même glyphe), pour la classe donnée.
 * `aucune` : cercle vide (pas de prévision).
 */
export function MarqueurLegende({ classe, sens }: { classe: ClasseVariation; sens?: "haut" | "bas" | "stable" }) {
  if (classe === "aucune") {
    return (
      <svg aria-hidden="true" width={TAILLE} height={TAILLE} viewBox={`0 0 ${TAILLE} ${TAILLE}`} className="shrink-0">
        <circle
          cx={C}
          cy={C}
          r={GEOMETRIE.rayon - 1}
          fill="var(--fond)"
          stroke="var(--bordure-forte)"
          strokeWidth={GEOMETRIE.traitVide}
        />
      </svg>
    );
  }
  const forme = sens ?? "haut";
  return (
    <svg aria-hidden="true" width={TAILLE} height={TAILLE} viewBox={`0 0 ${TAILLE} ${TAILLE}`} className="shrink-0">
      <circle
        cx={C}
        cy={C}
        r={GEOMETRIE.rayon}
        fill={`var(--donnee-${classe})`}
        stroke="var(--bordure-forte)"
        strokeWidth={GEOMETRIE.trait}
      />
      {classe === "alerte" ? (
        <circle
          cx={C}
          cy={C}
          r={GEOMETRIE.rayon + GEOMETRIE.anneauEcart}
          fill="none"
          stroke="var(--donnee-alerte)"
          strokeWidth={GEOMETRIE.anneauTrait}
        />
      ) : null}
      <g transform={`translate(${C} ${C}) scale(${ECHELLE}) translate(${-GEOMETRIE.icone / 2} ${-GEOMETRIE.icone / 2})`}>
        {forme === "stable" ? (
          <circle cx={GEOMETRIE.icone / 2} cy={GEOMETRIE.icone / 2} r={RAYON_DISQUE_GLYPHE} className={classeGlyphe(classe)} />
        ) : (
          <polygon points={pointsGlyphe(forme).map((p) => p.join(",")).join(" ")} className={classeGlyphe(classe)} />
        )}
      </g>
    </svg>
  );
}
