import { describe, expect, test } from "vitest";
import { formatCouverture, horizonSuivi, libelleAvantage } from "./suivi";

const NBSP = " ";

describe("libelleAvantage", () => {
  test("négatif : le modèle fait mieux, une décimale, espace insécable avant FCFA", () => {
    expect(libelleAvantage(-3.75)).toBe(`le modèle fait mieux de 3,8${NBSP}FCFA/kg`);
  });
  test("positif : la référence fait mieux", () => {
    expect(libelleAvantage(2)).toBe(`la référence fait mieux de 2,0${NBSP}FCFA/kg`);
  });
  test("zéro : égalité", () => {
    expect(libelleAvantage(0)).toBe("égalité");
  });
  test("un écart qui s'arrondit à zéro n'est pas présenté comme un avantage", () => {
    expect(libelleAvantage(0.04)).toBe("égalité");
    expect(libelleAvantage(-0.04)).toBe("égalité");
  });
  test("absent : non mesuré", () => {
    expect(libelleAvantage(null)).toBe("non mesuré");
  });
});

describe("formatCouverture", () => {
  test("pourcentage à une décimale avec espace insécable", () => {
    expect(formatCouverture(75)).toBe(`75,0${NBSP}%`);
    expect(formatCouverture(82.14)).toBe(`82,1${NBSP}%`);
  });
  test("absente : non mesurée", () => {
    expect(formatCouverture(null)).toBe("non mesurée");
  });
});

describe("horizonSuivi", () => {
  test("3 et 4 acceptés, tout le reste retombe sur 3", () => {
    expect(horizonSuivi("4")).toBe(4);
    expect(horizonSuivi("3")).toBe(3);
    expect(horizonSuivi(undefined)).toBe(3);
    expect(horizonSuivi("5")).toBe(3);
    expect(horizonSuivi("abc")).toBe(3);
    expect(horizonSuivi(["4", "3"])).toBe(4);
  });
});
