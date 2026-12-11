import { describe, expect, test } from "vitest";
import type { components } from "@/lib/api/types";
import {
  filtrerEtTrier,
  lireParametres,
  normaliser,
  PARAMETRES_DEFAUT,
  queryDepuisParametres,
  texteQualite,
  type ParametresListe,
} from "./liste";

type Ligne = components["schemas"]["LignePrevision"];

function ligne(partiel: Partial<Ligne> & { market_id: number }): Ligne {
  return {
    alerte: false,
    borne_basse: 90,
    borne_haute: 110,
    cereale: "mil",
    cereale_libelle: "mil",
    dernier_prix: 100,
    horizon: 3,
    libelle_reference: "naïve corrigée",
    marche: `Marché ${partiel.market_id}`,
    mois_cible: "2026-12",
    mois_origine: "2026-09",
    motif_absence: null,
    prevision: 100,
    qualite: { figees_24m: 0, manquants_24m: 0, suspects_24m: 0 },
    reference: 99,
    region: "Nord",
    region_libelle: "Nord",
    selectionnee: false,
    variation_pct: 0,
    ...partiel,
  };
}

const sans = (id: number) =>
  ligne({ market_id: id, prevision: null, variation_pct: null, borne_basse: null, borne_haute: null, alerte: false });

const base: ParametresListe = { ...PARAMETRES_DEFAUT };
const ids = (ls: Ligne[]) => ls.map((l) => l.market_id);

describe("filtrerEtTrier : priorité", () => {
  const lignes = [
    ligne({ market_id: 1, variation_pct: 15, alerte: false }),
    ligne({ market_id: 2, variation_pct: 8, alerte: true }),
    sans(3),
    ligne({ market_id: 4, variation_pct: 25, alerte: true }),
    ligne({ market_id: 5, variation_pct: -3, alerte: false }),
  ];
  test("risque de hausse d'abord, puis variation décroissante, sans prévision à la fin", () => {
    expect(ids(filtrerEtTrier(lignes, base))).toEqual([4, 2, 1, 5, 3]);
  });
  test("sens croissant : ordre inversé, sans prévision toujours à la fin", () => {
    expect(ids(filtrerEtTrier(lignes, { ...base, sens: "asc" }))).toEqual([5, 1, 2, 4, 3]);
  });
  test("ne modifie pas le tableau d'entrée", () => {
    const copie = [...lignes];
    filtrerEtTrier(lignes, base);
    expect(lignes).toEqual(copie);
  });
});

describe("filtrerEtTrier : variation", () => {
  const lignes = [
    ligne({ market_id: 1, variation_pct: 5 }),
    sans(2),
    ligne({ market_id: 3, variation_pct: -4 }),
    ligne({ market_id: 4, variation_pct: 12 }),
  ];
  test("décroissant et croissant : sans prévision en fin dans les deux sens", () => {
    expect(ids(filtrerEtTrier(lignes, { ...base, tri: "variation", sens: "desc" }))).toEqual([4, 1, 3, 2]);
    expect(ids(filtrerEtTrier(lignes, { ...base, tri: "variation", sens: "asc" }))).toEqual([3, 1, 4, 2]);
  });
});

describe("filtrerEtTrier : largeur et nom", () => {
  test("largeur = borne haute moins borne basse", () => {
    const lignes = [
      ligne({ market_id: 1, borne_basse: 100, borne_haute: 130 }),
      ligne({ market_id: 2, borne_basse: 100, borne_haute: 110 }),
      sans(3),
      ligne({ market_id: 4, borne_basse: 50, borne_haute: 150 }),
    ];
    expect(ids(filtrerEtTrier(lignes, { ...base, tri: "largeur", sens: "desc" }))).toEqual([4, 1, 2, 3]);
    expect(ids(filtrerEtTrier(lignes, { ...base, tri: "largeur", sens: "asc" }))).toEqual([2, 1, 4, 3]);
  });
  test("nom : ordre alphabétique français (accents ignorés au premier niveau), puis céréale", () => {
    const lignes = [
      ligne({ market_id: 1, marche: "Zabré" }),
      ligne({ market_id: 2, marche: "Réo", cereale_libelle: "sorgho" }),
      ligne({ market_id: 3, marche: "Réo", cereale_libelle: "maïs" }),
      ligne({ market_id: 4, marche: "Dori" }),
    ];
    expect(ids(filtrerEtTrier(lignes, { ...base, tri: "nom", sens: "asc" }))).toEqual([4, 3, 2, 1]);
    expect(ids(filtrerEtTrier(lignes, { ...base, tri: "nom", sens: "desc" }))).toEqual([1, 2, 3, 4]);
  });
});

describe("filtrerEtTrier : filtres", () => {
  const lignes = [
    ligne({ market_id: 1, region: "Nord", cereale: "mil", alerte: true, variation_pct: 25 }),
    ligne({ market_id: 2, region: "Sahel", cereale: "mil", variation_pct: 3 }),
    ligne({ market_id: 3, region: "Nord", cereale: "mais", variation_pct: 1 }),
    ligne({ market_id: 4, region: "Nord", cereale: "mil", marche: "Dédougou", variation_pct: 2 }),
    sans(5),
  ];
  test("alertesSeules garde les risques de hausse", () => {
    expect(ids(filtrerEtTrier(lignes, { ...base, alertesSeules: true }))).toEqual([1]);
  });
  test("régions et céréales : liste vide = pas de filtre", () => {
    expect(filtrerEtTrier(lignes, base)).toHaveLength(5);
    expect(ids(filtrerEtTrier(lignes, { ...base, regions: ["Sahel"] }))).toEqual([2]);
    expect(ids(filtrerEtTrier(lignes, { ...base, cereales: ["mais"] }))).toEqual([3]);
  });
  test("plusieurs filtres combinés", () => {
    const r = filtrerEtTrier(lignes, { ...base, regions: ["Nord"], cereales: ["mil"], alertesSeules: false });
    expect(ids(r)).toEqual([1, 4, 5]);
    expect(ids(filtrerEtTrier(lignes, { ...base, regions: ["Nord"], cereales: ["mil"], alertesSeules: true }))).toEqual([1]);
    expect(filtrerEtTrier(lignes, { ...base, regions: ["Sahel"], cereales: ["mais"] })).toEqual([]);
  });
  test("recherche sans casse ni accents, 'dedougou' trouve 'Dédougou'", () => {
    expect(ids(filtrerEtTrier(lignes, { ...base, recherche: "dedougou" }))).toEqual([4]);
    expect(ids(filtrerEtTrier(lignes, { ...base, recherche: "DÉDOUGOU" }))).toEqual([4]);
    expect(ids(filtrerEtTrier(lignes, { ...base, recherche: "  edou " }))).toEqual([4]);
  });
  test("recherche : 'Dedougou' sans accent dans les données", () => {
    const l = [ligne({ market_id: 9, marche: "Dedougou" })];
    expect(filtrerEtTrier(l, { ...base, recherche: "dedougou" })).toHaveLength(1);
  });
});

describe("normaliser", () => {
  test("minuscules et sans diacritiques", () => {
    expect(normaliser("Dédougou Ñ")).toBe("dedougou n");
  });
});

describe("paramètres d'URL", () => {
  test("lecture : valeurs par défaut", () => {
    expect(lireParametres(new URLSearchParams(""))).toEqual(PARAMETRES_DEFAUT);
  });
  test("aller-retour", () => {
    const p: ParametresListe = {
      regions: ["Nord", "Centre-Est"],
      cereales: ["mil"],
      alertesSeules: true,
      suivisSeuls: true,
      recherche: "dédougou",
      tri: "largeur",
      sens: "asc",
    };
    const q = new URLSearchParams(queryDepuisParametres(p));
    expect(lireParametres(q)).toEqual(p);
  });
  test("valeurs invalides ignorées ; défauts non écrits ; ?reunion= conservé", () => {
    expect(lireParametres(new URLSearchParams("tri=bidon&sens=x")).tri).toBe("priorite");
    expect(queryDepuisParametres(PARAMETRES_DEFAUT, "2026-12")).toBe("reunion=2026-12");
    expect(queryDepuisParametres(PARAMETRES_DEFAUT, null)).toBe("");
  });
});

describe("marchés suivis (suivis=1)", () => {
  const lignes = [ligne({ market_id: 1 }), ligne({ market_id: 2, cereale: "sorgho" }), ligne({ market_id: 2 }), ligne({ market_id: 3 })];

  test("lecture et écriture de suivis=1 ; ?reunion= conservé", () => {
    expect(lireParametres(new URLSearchParams("suivis=1")).suivisSeuls).toBe(true);
    expect(lireParametres(new URLSearchParams("suivis=oui")).suivisSeuls).toBe(false);
    expect(queryDepuisParametres({ ...base, suivisSeuls: true }, "2026-12")).toBe("reunion=2026-12&suivis=1");
  });

  test("seules les lignes des marchés suivis (toutes céréales)", () => {
    const r = filtrerEtTrier(lignes, { ...base, suivisSeuls: true }, new Set([2]));
    expect(r.map((l) => l.market_id)).toEqual([2, 2]);
  });

  test("filtre inactif : la liste des marchés suivis ne change rien", () => {
    expect(filtrerEtTrier(lignes, base, new Set([2]))).toHaveLength(4);
  });

  test("marchés suivis inconnus (API indisponible) : filtre ignoré", () => {
    expect(filtrerEtTrier(lignes, { ...base, suivisSeuls: true }, null)).toHaveLength(4);
  });
});

describe("texteQualite", () => {
  test("figées, suspectes et manquantes : accords et conjonctions", () => {
    expect(texteQualite({ figees_24m: 3, suspects_24m: 1, manquants_24m: 0 })).toBe(
      "3 valeurs figées et 1 variation suspecte sur 24 mois",
    );
    expect(texteQualite({ figees_24m: 1, suspects_24m: 0, manquants_24m: 0 })).toBe("1 valeur figée sur 24 mois");
    expect(texteQualite({ figees_24m: 2, suspects_24m: 2, manquants_24m: 1 })).toBe(
      "2 valeurs figées, 2 variations suspectes et 1 valeur manquante sur 24 mois",
    );
  });
  test("aucune anomalie : null (les manquants seuls ne déclenchent pas le pictogramme)", () => {
    expect(texteQualite({ figees_24m: 0, suspects_24m: 0, manquants_24m: 4 })).toBeNull();
  });
});
