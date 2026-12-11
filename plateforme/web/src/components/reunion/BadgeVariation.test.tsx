import { render, screen } from "@testing-library/react";
import { describe, expect, test } from "vitest";
import { BadgeVariation } from "./BadgeVariation";

const NBSP = "\u00a0";

describe("BadgeVariation", () => {
  test("hausse avec alerte : flèche, pourcentage signé, classe d'alerte", () => {
    const { container } = render(<BadgeVariation variationPct={12.3} alerte={true} />);
    expect(container.textContent).toContain("▲");
    expect(container.textContent).toContain(`+12,3${NBSP}%`);
    expect(container.firstElementChild).toHaveAttribute("data-classe", "alerte");
  });

  test("libellé accessible : « risque de hausse », jamais « hausse » seule pour l'alerte", () => {
    render(<BadgeVariation variationPct={12.3} alerte={true} />);
    expect(
      screen.getByText("hausse prévue de 12,3 %, risque de hausse"),
    ).toBeInTheDocument();
  });

  test("baisse : flèche vers le bas, sans mention d'alerte", () => {
    const { container } = render(<BadgeVariation variationPct={-5.5} alerte={false} />);
    expect(container.textContent).toContain("▼");
    expect(container.firstElementChild).toHaveAttribute("data-classe", "baisse");
    expect(screen.getByText("baisse prévue de 5,5 %")).toBeInTheDocument();
  });

  test("stable : le rond, jamais la couleur seule", () => {
    const { container } = render(<BadgeVariation variationPct={0.4} alerte={false} />);
    expect(container.textContent).toContain("●");
    expect(container.firstElementChild).toHaveAttribute("data-classe", "stable");
  });

  test("sans prévision : message explicite", () => {
    const { container } = render(<BadgeVariation variationPct={null} alerte={null} />);
    expect(container.textContent).toContain("pas de prévision");
    expect(container.firstElementChild).toHaveAttribute("data-classe", "aucune");
    expect(container.firstElementChild?.className).not.toContain("whitespace-nowrap");
  });
});
