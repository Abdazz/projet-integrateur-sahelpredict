import { describe, expect, test } from "vitest";
import type { components } from "@/lib/api/types";
import { assemblerSerie, graduationsPrix, libelleRepere, moisSuivant, reperesAxe, resumeSerie } from "./serie";

type Point = components["schemas"]["PointSerie"];
type Ligne = components["schemas"]["LignePrevision"];

/** Série mensuelle de `debut` à `fin` inclus, prix croissant de 100. */
function serie(debut: string, fin: string, trous: string[] = []): Point[] {
  const points: Point[] = [];
  let m = debut;
  let i = 0;
  for (;;) {
    points.push({ mois: m, prix: trous.includes(m) ? null : 100 + i, fige: false, suspect: false });
    if (m === fin) break;
    m = moisSuivant(m);
    i += 1;
  }
  return points;
}

const LIGNE = {
  alerte: false,
  borne_basse: 110,
  borne_haute: 150,
  cereale: "mil",
  cereale_libelle: "mil",
  dernier_prix: 130,
  horizon: 3,
  libelle_reference: "naïve corrigée",
  marche: "Boromo",
  market_id: 1,
  mois_cible: "2026-12",
  mois_origine: "2026-09",
  motif_absence: null,
  prevision: 130,
  qualite: { figees_24m: 0, manquants_24m: 0, suspects_24m: 0 },
  reference: 125,
  region: "Boucle Du Mouhoun",
  region_libelle: "Boucle Du Mouhoun",
  selectionnee: false,
  variation_pct: 0,
} as Ligne;

describe("moisSuivant", () => {
  test("passe d'une année à l'autre", () => {
    expect(moisSuivant("2026-12")).toBe("2027-01");
    expect(moisSuivant("2026-03")).toBe("2026-04");
  });
});

describe("assemblerSerie", () => {
  const points = serie("2015-01", "2026-09");

  test("le dernier point historique est le dernier mois de la série", () => {
    const g = assemblerSerie(points, LIGNE, "tout");
    const historique = g.filter((p) => p.prix !== null);
    expect(historique.at(-1)?.mois).toBe("2026-09");
  });

  test("les mois entre le dernier prix et le mois cible sont vides, la prévision est au mois cible", () => {
    const g = assemblerSerie(points, LIGNE, "tout");
    expect(g.map((p) => p.mois).slice(-4)).toEqual(["2026-09", "2026-10", "2026-11", "2026-12"]);
    expect(g.at(-1)).toMatchObject({ mois: "2026-12", prix: null, prevision: 130, bas: 110, haut: 150, reference: 125 });
    expect(g.at(-1)!.bas!).toBeLessThan(g.at(-1)!.prevision!);
    expect(g.at(-1)!.prevision!).toBeLessThan(g.at(-1)!.haut!);
  });

  test("bande, prévision et référence seulement au mois cible", () => {
    const g = assemblerSerie(points, LIGNE, "tout");
    for (const p of g.slice(0, -1)) {
      expect(p.prevision).toBeNull();
      expect(p.bas).toBeNull();
      expect(p.haut).toBeNull();
      expect(p.reference).toBeNull();
    }
  });

  test("fenêtre 24m : 24 mois d'historique puis les mois jusqu'à la cible", () => {
    const g = assemblerSerie(points, LIGNE, "24m");
    expect(g.filter((p) => p.mois <= "2026-09")).toHaveLength(24);
    expect(g[0].mois).toBe("2024-10");
    expect(g).toHaveLength(27);
  });

  test("fenêtre « tout » : commence au premier mois disponible", () => {
    const g = assemblerSerie(points, LIGNE, "tout");
    expect(g[0].mois).toBe("2015-01");
    expect(g).toHaveLength(points.length + 3);
  });

  test("un mois sans prix reste un trou (prix null), sans interpolation", () => {
    const avecTrou = serie("2015-01", "2026-09", ["2026-05"]);
    const g = assemblerSerie(avecTrou, LIGNE, "24m");
    expect(g.find((p) => p.mois === "2026-05")!.prix).toBeNull();
    expect(g.find((p) => p.mois === "2026-04")!.prix).not.toBeNull();
  });

  test("sans ligne ou sans prévision : l'historique seul", () => {
    expect(assemblerSerie(points, undefined, "tout")).toHaveLength(points.length);
    const sans = { ...LIGNE, prevision: null, borne_basse: null, borne_haute: null, reference: null };
    const g = assemblerSerie(points, sans, "tout");
    expect(g).toHaveLength(points.length);
    expect(g.every((p) => p.prevision === null)).toBe(true);
  });

  test("référence seule quand la prévision manque mais pas la référence : au mois cible", () => {
    const g = assemblerSerie(points, { ...LIGNE, prevision: null, borne_basse: null, borne_haute: null }, "tout");
    expect(g.at(-1)).toMatchObject({ mois: "2026-12", prevision: null, reference: 125 });
  });

  test("série plus courte que 24 mois : tout est gardé", () => {
    const g = assemblerSerie(serie("2026-01", "2026-09"), LIGNE, "24m");
    expect(g[0].mois).toBe("2026-01");
  });

  test("les indicateurs figé et suspect sont conservés", () => {
    const p = serie("2026-01", "2026-09");
    p[3] = { ...p[3], fige: true };
    p[4] = { ...p[4], suspect: true };
    const g = assemblerSerie(p, LIGNE, "tout");
    expect(g[3].fige).toBe(true);
    expect(g[4].suspect).toBe(true);
  });
});

describe("resumeSerie", () => {
  test("résume la série en français avec les prix extrêmes et la prévision", () => {
    const g = assemblerSerie(serie("2025-01", "2026-09"), LIGNE, "tout");
    const t = resumeSerie(g, "mil", "Boromo");
    expect(t).toContain("Boromo");
    expect(t).toContain("janvier 2025");
    expect(t).toContain("septembre 2026");
    expect(t).toContain("décembre 2026");
    expect(t).not.toMatch(/[\u2013\u2014]/);
  });
});

describe("repères de l'axe", () => {
  const tout = serie("2015-01", "2026-12").map((p) => p.mois);
  test("« tout » : un repère par année, un sur deux en étroit", () => {
    expect(reperesAxe(tout, "tout", false)).toHaveLength(12);
    expect(reperesAxe(tout, "tout", true)).toEqual(["2015-01", "2017-01", "2019-01", "2021-01", "2023-01", "2025-01"]);
    expect(libelleRepere("2017-01", "tout")).toBe("2017");
  });
  test("« 24m » : un repère par trimestre, par semestre en étroit", () => {
    const m = serie("2024-10", "2026-12").map((p) => p.mois);
    expect(reperesAxe(m, "24m", false)).toEqual(["2025-01", "2025-04", "2025-07", "2025-10", "2026-01", "2026-04", "2026-07", "2026-10"].filter((x) => m.includes(x)).concat(["2024-10"]).sort());
    expect(reperesAxe(m, "24m", true)).toEqual(["2025-01", "2025-07", "2026-01", "2026-07"]);
    expect(libelleRepere("2025-01", "24m")).toBe("janv. 2025");
  });
});

describe("graduations de l'axe des prix", () => {
  test("pas régulier, bornes comprises, au plus 6 repères", () => {
    expect(graduationsPrix([232, 395])).toEqual([200, 250, 300, 350, 400]);
    const g = graduationsPrix([171, 299]);
    expect(g.length).toBeLessThanOrEqual(6);
    expect(g[0]).toBeLessThanOrEqual(171);
    expect(g.at(-1)).toBeGreaterThanOrEqual(299);
  });
  test("libellé court en étroit", () => {
    expect(libelleRepere("2025-01", "24m", true)).toBe("janv. 25");
  });
});
