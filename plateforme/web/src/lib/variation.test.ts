import { describe, expect, test } from "vitest";
import { classeVariation, sensVariation } from "./variation";

describe("classeVariation", () => {
  test.each([
    [12, true, "alerte"],
    [5, false, "hausse"],
    [1.5, false, "stable"],
    [-4, false, "baisse"],
    [null, null, "aucune"],
  ] as const)("classeVariation(%s, %s) = %s", (v, a, attendu) => {
    expect(classeVariation(v, a)).toBe(attendu);
  });

  test("bornes : exactement +2 et -2 sont stables", () => {
    expect(classeVariation(2, false)).toBe("stable");
    expect(classeVariation(-2, false)).toBe("stable");
    expect(classeVariation(2.01, false)).toBe("hausse");
    expect(classeVariation(-2.01, false)).toBe("baisse");
  });

  test("l'alerte l'emporte même sans variation connue", () => {
    expect(classeVariation(null, true)).toBe("alerte");
  });
});

describe("sensVariation", () => {
  test.each([
    [5, "▲"],
    [-4, "▼"],
    [1.5, "●"],
    [-1.5, "●"],
    [2, "●"],
    [-2, "●"],
    [null, null],
  ] as const)("sensVariation(%s) = %s", (v, attendu) => {
    expect(sensVariation(v)).toBe(attendu);
  });

  test("la flèche suit le signe, jamais l'alerte", () => {
    // Une alerte (hausse prévue) sur une variation négative garde ▼.
    expect(classeVariation(-3, true)).toBe("alerte");
    expect(sensVariation(-3)).toBe("▼");
  });
});
