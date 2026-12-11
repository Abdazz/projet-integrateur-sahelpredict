import type { components } from "@/lib/api/types";
import { avecReunion } from "@/lib/reunion";
import { classeVariation, sensVariation, type ClasseVariation } from "@/lib/variation";

export type Ligne = components["schemas"]["LignePrevision"];
export type Marche = components["schemas"]["MarcheSortie"];

/** Un marché de la carte pour la céréale choisie : sa ligne de prévision (ou rien) et son rendu. */
export type EntiteCarte = {
  marche: Marche;
  ligne: Ligne | null;
  classe: ClasseVariation;
  sens: "▲" | "▼" | "●" | null;
  /** Risque de hausse : anneau `--donnee-alerte`. */
  alerte: boolean;
};

/** Ordre d'affichage des céréales ; « mil » est le choix par défaut. */
const ORDRE = ["mil", "sorgho", "mais"];

export type Cereale = { code: string; libelle: string };

/** Céréales présentes dans les lignes (mil d'abord), avec le libellé fourni par l'API. */
export function cerealesDisponibles(lignes: readonly Ligne[]): Cereale[] {
  const vues = new Map<string, string>();
  for (const l of lignes) if (!vues.has(l.cereale)) vues.set(l.cereale, l.cereale_libelle);
  const rang = (code: string) => {
    const i = ORDRE.indexOf(code);
    return i === -1 ? ORDRE.length : i;
  };
  return [...vues.entries()]
    .map(([code, libelle]) => ({ code, libelle }))
    .sort((a, b) => rang(a.code) - rang(b.code) || a.code.localeCompare(b.code));
}

/** Une entité par marché connu de `GET /marches` ; jointure par `market_id` avec les lignes de la céréale. */
export function entitesMarches(
  marches: readonly Marche[],
  lignes: readonly Ligne[],
  cereale: string,
): EntiteCarte[] {
  const parMarche = new Map<number, Ligne>();
  for (const l of lignes) if (l.cereale === cereale) parMarche.set(l.market_id, l);
  return marches.map((marche) => {
    const brute = parMarche.get(marche.market_id) ?? null;
    // Sans prévision (ligne absente ou prevision nulle) : aucune classe de couleur ni sens, cercle vide.
    const ligne = brute;
    const variation = ligne && ligne.prevision !== null ? ligne.variation_pct : null;
    const alerte = Boolean(ligne && ligne.prevision !== null && ligne.alerte);
    return {
      marche,
      ligne,
      classe: classeVariation(variation, alerte),
      sens: sensVariation(variation),
      alerte,
    };
  });
}

export function aPrevision(e: EntiteCarte): boolean {
  return e.ligne !== null && e.ligne.prevision !== null;
}

export function nombreRisques(entites: readonly EntiteCarte[]): number {
  return entites.filter((e) => e.alerte).length;
}

/** Texte alternatif de la carte (canevas `role="img"`) ; l'aperçu compact n'a pas de liste sous lui. */
export function resumeCarte(
  entites: readonly EntiteCarte[],
  libelleCereale: string,
  compacte = false,
): string {
  const n = entites.length;
  const r = nombreRisques(entites);
  const risques = r === 0 ? "aucun risque de hausse" : r === 1 ? "1 risque de hausse" : `${r} risques de hausse`;
  const sans = entites.filter((e) => !aPrevision(e)).length;
  const absents = sans > 0 ? `, ${sans} sans prévision` : "";
  const corps = `${n} marché${n > 1 ? "s" : ""} du Burkina Faso, ${libelleCereale}\u00a0: ${risques}${absents}`;
  return compacte
    ? `Aperçu de la carte\u00a0: ${corps}\u00a0; ouvrir la carte complète`
    : `Carte de ${corps}. La liste des marchés est disponible sous la carte.`;
}

/**
 * Géométrie des marqueurs, partagée par la carte et la légende : un marqueur de légende est
 * exactement un marqueur de carte (rayon, contour, anneau, glyphe).
 */
export const GEOMETRIE = {
  rayon: 11,
  rayonCompact: 6,
  /** Contour foncé de chaque cercle (`--bordure-forte`), pour qu'aucun marqueur ne se perde sur le fond. */
  trait: 1.5,
  traitVide: 2,
  anneauEcart: 5,
  anneauTrait: 3,
  anneauTraitCompact: 2,
  /** Les icônes sont dessinées sur 48 px (pixelRatio 2) puis réduites par `icone`. */
  icone: 48,
  echelleIcone: 0.95,
  echelleIconeCompacte: 0.6,
} as const;

/** Sommets (grille de 48 px) du triangle ▲ ou ▼ ; le disque ● est un cercle de rayon 8 au centre. */
export function pointsGlyphe(forme: "haut" | "bas"): [number, number][] {
  return forme === "haut"
    ? [[24, 11], [36, 35], [12, 35]]
    : [[24, 37], [36, 13], [12, 13]];
}
export const RAYON_DISQUE_GLYPHE = 8;

/** Que faire d'un clic sur la carte (pur : testé sans MapLibre). */
export type ActionClic =
  | { type: "naviguer"; href: string }
  | { type: "epingler"; id: number }
  | { type: "fermer" };

export function actionClic(
  id: number | null,
  survolable: boolean,
  reunion: string | null | undefined,
): ActionClic {
  if (id === null) return { type: "fermer" };
  return survolable ? { type: "naviguer", href: hrefMarche(id, reunion) } : { type: "epingler", id };
}

/** Adresse de la fiche d'un marché, avec le mois de réunion s'il est valide. */
export function hrefMarche(marketId: number, reunion: string | null | undefined): string {
  return avecReunion(`/marches/${marketId}`, reunion);
}

/** Propriétés d'un point de la couche des marchés. */
export type ProprietesPoint = {
  id: number;
  classe: ClasseVariation;
  /** Nom de l'icône de direction (sans prévision : aucune). */
  icone: string;
  alerte: boolean;
};

export type PointCarte = {
  type: "Feature";
  properties: ProprietesPoint;
  geometry: { type: "Point"; coordinates: [number, number] };
};

export type CollectionPoints = { type: "FeatureCollection"; features: PointCarte[] };

export const ICONE_AUCUNE = "aucune";

export function nomIcone(sens: "▲" | "▼" | "●" | null, claire: boolean): string {
  if (sens === null) return ICONE_AUCUNE;
  const forme = sens === "▲" ? "haut" : sens === "▼" ? "bas" : "stable";
  return `sens-${forme}-${claire ? "claire" : "sombre"}`;
}

/** Luminance relative (WCAG) d'une couleur `#rrggbb`. */
export function luminance(hex: string): number {
  const m = /^#?([0-9a-f]{6})$/i.exec(hex.trim());
  if (!m) return 0;
  const [r, g, b] = [0, 2, 4].map((i) => {
    const c = parseInt(m[1].slice(i, i + 2), 16) / 255;
    return c <= 0.03928 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4;
  });
  return 0.2126 * r + 0.7152 * g + 0.0722 * b;
}

/** Vrai si un glyphe clair est plus lisible sur cette couleur de fond. */
export function glypheClair(fond: string): boolean {
  // Seuil : au-dessus, le texte sombre #1b1f33 donne le meilleur contraste.
  return luminance(fond) < 0.18;
}

export type Palette = Record<
  | "fond"
  | "surface"
  | "bordure"
  | "bordureForte"
  | "texte"
  | "marque"
  | "baisse"
  | "stable"
  | "hausse"
  | "alerte",
  string
>;

const VARIABLES: Record<keyof Palette, string> = {
  fond: "--fond",
  surface: "--surface",
  bordure: "--bordure",
  bordureForte: "--bordure-forte",
  texte: "--texte",
  marque: "--marque",
  baisse: "--donnee-baisse",
  stable: "--donnee-stable",
  hausse: "--donnee-hausse",
  alerte: "--donnee-alerte",
};

/** Lit les jetons de couleur courants (thème clair ou sombre) sur l'élément racine. */
export function lirePalette(racine: Element): Palette {
  const style = getComputedStyle(racine);
  const palette = {} as Palette;
  for (const [cle, variable] of Object.entries(VARIABLES) as [keyof Palette, string][]) {
    palette[cle] = style.getPropertyValue(variable).trim();
  }
  return palette;
}

/** Collection de points pour MapLibre ; l'icône est choisie d'après la lisibilité sur la couleur de la classe. */
export function versGeoJSON(entites: readonly EntiteCarte[], palette: Palette): CollectionPoints {
  return {
    type: "FeatureCollection",
    features: entites.map((e) => {
      const fond = e.classe === "aucune" ? palette.fond : palette[e.classe];
      return {
        type: "Feature",
        properties: {
          id: e.marche.market_id,
          classe: e.classe,
          icone: nomIcone(e.sens, glypheClair(fond)),
          alerte: e.alerte,
        },
        geometry: { type: "Point", coordinates: [e.marche.longitude, e.marche.latitude] },
      };
    }),
  };
}

/** Emprise du Burkina (lon min, lat min, lon max, lat max) : cadrage initial de la carte. */
export const EMPRISE_BURKINA: [number, number, number, number] = [-5.52, 9.4, 2.41, 15.08];
