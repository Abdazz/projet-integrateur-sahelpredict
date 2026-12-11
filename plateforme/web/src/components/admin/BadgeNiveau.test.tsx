import { render, screen } from "@testing-library/react";
import { describe, expect, test } from "vitest";
import { BadgeNiveau } from "./BadgeNiveau";

describe("BadgeNiveau", () => {
  test.each([
    ["ok", "Conforme", "✓"],
    ["attention", "À examiner", "⚠"],
    ["bloquant", "Bloquant", "✕"],
    ["alerte", "Seuil dépassé", "✕"],
  ])("niveau %s : libellé de l'API et icône, l'information ne repose pas sur la couleur", (niveau, libelle, icone) => {
    const { container } = render(<BadgeNiveau niveau={niveau} libelle={libelle} />);
    const badge = screen.getByText(libelle).closest("[data-niveau]");
    expect(badge).not.toBeNull();
    expect(badge).toHaveAttribute("data-niveau", niveau);
    expect(container.querySelector(`[data-icone="${icone}"]`)).not.toBeNull();
  });

  test("le texte affiché est exactement le libellé reçu, jamais réécrit", () => {
    render(<BadgeNiveau niveau="ok" libelle="Libellé venu de l'API" />);
    expect(screen.getByText("Libellé venu de l'API")).toBeInTheDocument();
    expect(screen.queryByText("Conforme")).toBeNull();
  });

  test("attention et ok portent un contour (couleurs sous 3:1 sur le fond)", () => {
    const { rerender, container } = render(<BadgeNiveau niveau="attention" libelle="À examiner" />);
    expect(container.firstElementChild?.className).toMatch(/\bborder\b/);
    rerender(<BadgeNiveau niveau="ok" libelle="Conforme" />);
    expect(container.firstElementChild?.className).toMatch(/\bborder\b/);
  });
});
