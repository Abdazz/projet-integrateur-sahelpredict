import type { components } from "@/lib/api/types";
import { formatMois, formatNombre } from "@/lib/format";

type Point = components["schemas"]["PointSerie"];
type Ligne = components["schemas"]["LignePrevision"];

export type Fenetre = "24m" | "tout";

/** Un mois du graphique. Prévision, bande et référence ne sont renseignées qu'au mois cible. */
export type PointGraphique = {
  mois: string;
  prix: number | null;
  prevision: number | null;
  bas: number | null;
  haut: number | null;
  reference: number | null;
  fige: boolean;
  suspect: boolean;
};

const MOIS_FENETRE = 24;

/** « 2026-12 » donne « 2027-01 ». */
export function moisSuivant(m: string): string {
  const [a, mo] = m.split("-").map(Number);
  return mo === 12 ? `${a + 1}-01` : `${a}-${String(mo + 1).padStart(2, "0")}`;
}

/**
 * Données du graphique : l'historique (24 derniers mois ou tout depuis le premier mois disponible), puis
 * les mois jusqu'au mois cible, laissés vides (aucune interpolation). La prévision, sa bande à 80 % et la
 * valeur de l'autre méthode sont placées au mois cible seulement.
 */
export function assemblerSerie(points: readonly Point[], ligne: Ligne | undefined, fenetre: Fenetre): PointGraphique[] {
  const retenus = fenetre === "24m" ? points.slice(-MOIS_FENETRE) : points;
  const vide = { prevision: null, bas: null, haut: null, reference: null };
  const donnees: PointGraphique[] = retenus.map((p) => ({
    mois: p.mois,
    prix: p.prix,
    fige: p.fige,
    suspect: p.suspect,
    ...vide,
  }));
  if (!ligne || (ligne.prevision === null && ligne.reference === null)) return donnees;

  const cible = ligne.mois_cible;
  const dernier = donnees.at(-1)?.mois;
  if (dernier !== undefined) {
    for (let m = moisSuivant(dernier); m <= cible; m = moisSuivant(m)) {
      donnees.push({ mois: m, prix: null, fige: false, suspect: false, ...vide });
    }
  }
  const au = donnees.find((p) => p.mois === cible);
  if (au) {
    au.prevision = ligne.prevision;
    au.reference = ligne.reference;
    if (ligne.prevision !== null) {
      au.bas = ligne.borne_basse;
      au.haut = ligne.borne_haute;
    }
  }
  return donnees;
}

const prix = (n: number) => `${formatNombre(n, 0)} FCFA/kg`;

/** Texte de remplacement du graphique : ce qu'un lecteur d'écran doit savoir de la série. */
export function resumeSerie(donnees: readonly PointGraphique[], cereale: string, marche: string): string {
  const reels = donnees.filter((p) => p.prix !== null);
  if (reels.length === 0) return `Prix du ${cereale} à ${marche} : aucune donnée.`;
  const premier = reels[0];
  const dernier = reels.at(-1)!;
  const bas = reels.reduce((a, p) => (p.prix! < a.prix! ? p : a));
  const haut = reels.reduce((a, p) => (p.prix! > a.prix! ? p : a));
  let t =
    `Prix de détail du ${cereale} à ${marche}, de ${formatMois(premier.mois)} à ${formatMois(dernier.mois)}. ` +
    `Dernier prix ${prix(dernier.prix!)} en ${formatMois(dernier.mois)}. ` +
    `Minimum ${prix(bas.prix!)} en ${formatMois(bas.mois)}, maximum ${prix(haut.prix!)} en ${formatMois(haut.mois)}.`;
  const cible = donnees.find((p) => p.prevision !== null);
  if (cible) {
    t += ` Prévision pour ${formatMois(cible.mois)} : ${prix(cible.prevision!)}`;
    if (cible.bas !== null && cible.haut !== null) t += `, intervalle à 80 % de ${formatNombre(cible.bas, 0)} à ${formatNombre(cible.haut, 0)}`;
    t += ".";
  }
  return t;
}

const COURTS = ["janv.", "févr.", "mars", "avr.", "mai", "juin", "juil.", "août", "sept.", "oct.", "nov.", "déc."];

/** « 2026-09 » donne « sept. 2026 » (axe et info-bulle compacts). */
export function moisCourt(m: string): string {
  const [a, mo] = m.split("-").map(Number);
  return `${COURTS[mo - 1]} ${a}`;
}

/**
 * Mois étiquetés sur l'axe horizontal : peu de repères, pour rester lisible sur un écran étroit.
 * « tout » : un repère par janvier (un sur deux en étroit) ; « 24m » : un trimestre (un semestre en étroit).
 */
export function reperesAxe(mois: readonly string[], fenetre: Fenetre, etroit: boolean): string[] {
  if (fenetre === "tout") {
    const premiere = Number(mois[0]?.slice(0, 4));
    return mois.filter((m) => m.endsWith("-01") && (!etroit || (Number(m.slice(0, 4)) - premiere) % 2 === 0));
  }
  const pas = etroit ? 6 : 3;
  return mois.filter((m) => (Number(m.slice(5)) - 1) % pas === 0);
}

/** Libellé d'un repère de l'axe : l'année seule pour « tout », sinon mois court et année. */
export function libelleRepere(m: string, fenetre: Fenetre, etroit = false): string {
  if (fenetre === "tout") return m.slice(0, 4);
  return etroit ? `${moisCourt(m).slice(0, -4)}${m.slice(2, 4)}` : moisCourt(m);
}

/** Graduations régulières de l'axe des prix (pas de 5, 10, 20, 25, 50 ou 100), bornes comprises. */
export function graduationsPrix(valeurs: readonly number[], maxRepères = 6): number[] {
  if (valeurs.length === 0) return [0, 50, 100];
  const bas = Math.min(...valeurs);
  const haut = Math.max(...valeurs);
  const pas = [5, 10, 20, 25, 50, 100, 200].find((p) => Math.ceil(haut / p) - Math.floor(bas / p) + 1 <= maxRepères) ?? 500;
  const debut = Math.max(0, Math.floor(bas / pas) * pas);
  const fin = Math.ceil(haut / pas) * pas;
  const reperes: number[] = [];
  for (let v = debut; v <= fin; v += pas) reperes.push(v);
  return reperes.length > 1 ? reperes : [debut, debut + pas];
}
