import { render, screen } from "@testing-library/react";
import { describe, expect, test } from "vitest";
import { ChiffresCles } from "./ChiffresCles";

describe("ChiffresCles", () => {
  test("« marchés couverts » (et non « suivis », réservé aux marchés suivis par l'utilisateur)", () => {
    const { container } = render(
      <ChiffresCles chiffres={{ alertes: 2, marches_suivis: 40, variation_moyenne_pct: { mil: 1, sorgho: null, mais: -2 } }} lignes={[]} />,
    );
    expect(screen.getByText("marchés couverts")).toBeInTheDocument();
    expect(screen.getByText("Variation moyenne prévue sur les marchés couverts")).toBeInTheDocument();
    expect(container.textContent).not.toMatch(/marchés suivis/);
  });
});
