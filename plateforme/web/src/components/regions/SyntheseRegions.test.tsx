import { render, screen, within } from "@testing-library/react";
import { describe, expect, test } from "vitest";
import type { components } from "@/lib/api/types";
import { grouperParRegion, marchesParRegion, SyntheseRegions } from "./SyntheseRegions";

type S = components["schemas"]["SyntheseRegion"];
const s = (region: string, cereale: string, extra: Partial<S> = {}): S =>
  ({ region, region_libelle: region, cereale, alertes: 0, variation_moyenne_pct: -3, marches_en_alerte: [], ...extra }) as S;

describe("grouperParRegion", () => {
  test("regroupe par région dans l'ordre de l'API et trie mil, sorgho, maïs", () => {
    const g = grouperParRegion([s("Nord", "mais"), s("Est", "mil"), s("Nord", "mil"), s("Nord", "sorgho")]);
    expect(g.map((x) => x.region)).toEqual(["Nord", "Est"]);
    expect(g[0].lignes.map((l) => l.cereale)).toEqual(["mil", "sorgho", "mais"]);
  });
  test("une céréale inconnue passe en dernier", () => {
    const g = grouperParRegion([s("Nord", "fonio"), s("Nord", "mais")]);
    expect(g[0].lignes.map((l) => l.cereale)).toEqual(["mais", "fonio"]);
  });
  test("liste vide", () => {
    expect(grouperParRegion([])).toEqual([]);
  });
});

describe("marchesParRegion", () => {
  test("compte les marchés distincts par région", () => {
    const m = marchesParRegion([
      { region: "Nord", market_id: 1 },
      { region: "Nord", market_id: 1 },
      { region: "Nord", market_id: 2 },
      { region: "Est", market_id: 3 },
    ]);
    expect(m.get("Nord")).toBe(2);
    expect(m.get("Est")).toBe(1);
  });
});

describe("SyntheseRegions", () => {
  test("une seule colonne « Risques de hausse » avec le nombre et les noms, et le nombre de marchés couverts", () => {
    render(
      <SyntheseRegions
        donnees={[s("Nord", "mil", { alertes: 2, marches_en_alerte: ["Kaya", "Titao"] }), s("Nord", "mais")]}
        libelles={new Map([["mil", "mil"], ["mais", "maïs"]])}
        couverts={new Map([["Nord", 4]])}
      />,
    );
    const tableau = screen.getAllByRole("table")[0];
    const entetes = within(tableau).getAllByRole("columnheader").map((h) => h.textContent);
    expect(entetes).toEqual(["Région", "Céréale", "Risques de hausse", "Variation moyenne prévue"]);
    expect(tableau.textContent).toMatch(/2\u00a0: Kaya, Titao/);
    expect(within(tableau).getByText("Aucun")).toBeInTheDocument();
    expect(within(tableau).getByText("4 marchés couverts")).toBeInTheDocument();
  });
});
