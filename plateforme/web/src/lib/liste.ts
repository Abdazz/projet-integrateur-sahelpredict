import type { components } from "@/lib/api/types";

type Ligne = components["schemas"]["LignePrevision"];

export type Tri = "priorite" | "variation" | "largeur" | "nom";
export type Sens = "asc" | "desc";

export type ParametresListe = {
  /** Valeurs de `region` (liste vide : toutes). */
  regions: string[];
  /** Codes de céréale (liste vide : toutes). */
  cereales: string[];
  alertesSeules: boolean;
  /** Seulement les marchés suivis par le compte (`suivis=1`). */
  suivisSeuls: boolean;
  recherche: string;
  tri: Tri;
  sens: Sens;
};

export const PARAMETRES_DEFAUT: ParametresListe = {
  regions: [],
  cereales: [],
  alertesSeules: false,
  suivisSeuls: false,
  recherche: "",
  tri: "priorite",
  sens: "desc",
};

/** Minuscules, sans signes diacritiques (NFD), espaces de bord retirés. */
export function normaliser(texte: string): string {
  return texte
    .normalize("NFD")
    .replace(/[̀-ͯ]/g, "")
    .toLowerCase()
    .trim();
}

const parNom = (a: Ligne, b: Ligne) =>
  a.marche.localeCompare(b.marche, "fr") || a.cereale_libelle.localeCompare(b.cereale_libelle, "fr");

/** Valeur numérique du tri, ou null si la ligne n'a pas la valeur (elle passe alors en fin de liste). */
function valeurTri(l: Ligne, tri: Tri): number | null {
  if (l.prevision === null) return null;
  switch (tri) {
    case "variation":
      return l.variation_pct;
    case "largeur":
      return l.borne_basse !== null && l.borne_haute !== null ? l.borne_haute - l.borne_basse : null;
    case "priorite":
      return l.variation_pct;
    case "nom":
      return 0;
  }
}

/**
 * Filtre puis trie. `priorite` : risque de hausse d'abord, puis variation décroissante (sens `desc`, ordre naturel) ;
 * `asc` inverse l'ordre. Les lignes sans prévision (ou sans la valeur triée) sont toujours en fin de liste.
 * `suivis` : identifiants des marchés suivis ; s'ils sont inconnus (`null`, API indisponible), `suivisSeuls` est ignoré.
 */
export function filtrerEtTrier(
  lignes: readonly Ligne[],
  p: ParametresListe,
  suivis: ReadonlySet<number> | null = null,
): Ligne[] {
  const requete = normaliser(p.recherche);
  const gardees = lignes.filter(
    (l) =>
      (p.regions.length === 0 || p.regions.includes(l.region)) &&
      (p.cereales.length === 0 || p.cereales.includes(l.cereale)) &&
      (!p.alertesSeules || l.alerte) &&
      (!p.suivisSeuls || suivis === null || suivis.has(l.market_id)) &&
      (requete === "" || normaliser(l.marche).includes(requete)),
  );
  const signe = p.sens === "desc" ? 1 : -1;
  return gardees.sort((a, b) => {
    const va = valeurTri(a, p.tri);
    const vb = valeurTri(b, p.tri);
    if (va === null || vb === null) {
      if (va === null && vb === null) return parNom(a, b);
      return va === null ? 1 : -1;
    }
    if (p.tri === "nom") return -signe * parNom(a, b);
    if (p.tri === "priorite" && a.alerte !== b.alerte) return a.alerte ? -signe : signe;
    return signe * (vb - va) || parNom(a, b);
  });
}

const TRIS: readonly Tri[] = ["priorite", "variation", "largeur", "nom"];

/** Lit les paramètres de liste dans une requête d'URL ; toute valeur invalide retombe sur le défaut. */
export function lireParametres(q: URLSearchParams): ParametresListe {
  const tri = q.get("tri");
  const sens = q.get("sens");
  return {
    regions: q.getAll("region"),
    cereales: q.getAll("cereale"),
    alertesSeules: q.get("alertes") === "1",
    suivisSeuls: q.get("suivis") === "1",
    recherche: q.get("q") ?? "",
    tri: TRIS.includes(tri as Tri) ? (tri as Tri) : PARAMETRES_DEFAUT.tri,
    sens: sens === "asc" || sens === "desc" ? sens : PARAMETRES_DEFAUT.sens,
  };
}

/** Requête d'URL (sans « ? ») : seuls les paramètres non défaut sont écrits ; `?reunion=` est conservé. */
export function queryDepuisParametres(p: ParametresListe, reunion?: string | null): string {
  const q = new URLSearchParams();
  if (reunion) q.set("reunion", reunion);
  for (const r of p.regions) q.append("region", r);
  for (const c of p.cereales) q.append("cereale", c);
  if (p.alertesSeules) q.set("alertes", "1");
  if (p.suivisSeuls) q.set("suivis", "1");
  if (p.recherche.trim() !== "") q.set("q", p.recherche);
  if (p.tri !== PARAMETRES_DEFAUT.tri) q.set("tri", p.tri);
  if (p.sens !== PARAMETRES_DEFAUT.sens) q.set("sens", p.sens);
  return q.toString();
}

type Qualite = components["schemas"]["Qualite"];

const pluriel = (n: number, un: string, plusieurs: string) => `${n} ${n === 1 ? un : plusieurs}`;

/**
 * Texte de l'info-bulle « Qualité », ou null s'il n'y a ni valeur figée ni variation suspecte
 * (aucun pictogramme dans ce cas). Les valeurs manquantes sont citées quand il y en a.
 */
export function texteQualite(q: Qualite): string | null {
  if (q.figees_24m <= 0 && q.suspects_24m <= 0) return null;
  const parts: string[] = [];
  if (q.figees_24m > 0) parts.push(pluriel(q.figees_24m, "valeur figée", "valeurs figées"));
  if (q.suspects_24m > 0) parts.push(pluriel(q.suspects_24m, "variation suspecte", "variations suspectes"));
  if (q.manquants_24m > 0) parts.push(pluriel(q.manquants_24m, "valeur manquante", "valeurs manquantes"));
  const dernier = parts.pop() as string;
  const liste = parts.length > 0 ? `${parts.join(", ")} et ${dernier}` : dernier;
  return `${liste} sur 24 mois`;
}
