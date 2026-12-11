import { render } from "@testing-library/react";
import { describe, expect, test } from "vitest";
import type { PointGraphique } from "@/lib/serie";
import type { Palette } from "@/lib/use-palette";
import { COTE_REFERENCE, MarqueCourbe, MarquePrevision, MarqueReference, RAYON_PREVISION } from "./marques";

const c = { marque: "#2e3a87", ocre: "#d08a1e", texte: "#1b1f33", fond: "#fff", "donnee-stable": "#c9ced2" } as unknown as Palette;
const pt = (p: Partial<PointGraphique>): PointGraphique => ({
  mois: "2027-01", prix: null, prevision: 279, bas: 234, haut: 338, reference: 271, fige: false, suspect: false, statut: "a_venir", ...p,
});
const dans = (el: React.ReactNode) => render(<svg>{el}</svg>).container.querySelector("svg")!;

describe("marqueurs de la cible", () => {
  test("référence et prévision sont au même x exact (aucun décalage)", () => {
    const ref = dans(MarqueReference(c, { cx: 500, cy: 210, payload: pt({}) })).querySelector("[data-marque=reference]")!;
    const prev = dans(MarquePrevision(c, { cx: 500, cy: 200, payload: pt({}) })).querySelector("[data-marque=prevision]")!;
    expect(Number(ref.getAttribute("x")) + COTE_REFERENCE / 2).toBe(500);
    expect(ref.getAttribute("transform")).toBe("rotate(45 500 210)");
    expect(prev.getAttribute("cx")).toBe("500");
  });
  test("le losange déborde du cercle : les deux restent visibles quand les valeurs sont proches", () => {
    expect((COTE_REFERENCE / 2) * Math.SQRT2).toBeGreaterThan(RAYON_PREVISION + 2);
  });
  test("pas de marqueur sans valeur", () => {
    expect(dans(MarqueReference(c, { cx: 1, cy: 1, payload: pt({ reference: null }) })).querySelector("[data-marque]")).toBeNull();
    expect(dans(MarquePrevision(c, { cx: 1, cy: 1, payload: pt({ prevision: null }) })).querySelector("[data-marque]")).toBeNull();
  });
  test("courbe : le suspect prime sur le figé", () => {
    const m = dans(MarqueCourbe(c, { cx: 1, cy: 1, payload: pt({ prix: 100, fige: true, suspect: true }) })).querySelector("[data-marque]")!;
    expect(m.getAttribute("data-marque")).toBe("suspect");
  });
});
