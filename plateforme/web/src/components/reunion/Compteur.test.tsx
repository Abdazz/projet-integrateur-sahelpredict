import { render, screen } from "@testing-library/react";
import { afterEach, describe, expect, test, vi } from "vitest";
import { Compteur } from "./Compteur";

function mouvementReduit(reduit: boolean) {
  vi.spyOn(window, "matchMedia").mockImplementation(
    (query: string) =>
      ({
        matches: reduit && query.includes("prefers-reduced-motion"),
        media: query,
        addEventListener: () => {},
        removeEventListener: () => {},
      }) as unknown as MediaQueryList,
  );
}

afterEach(() => {
  vi.restoreAllMocks();
  vi.unstubAllGlobals();
});

describe("Compteur", () => {
  test("mouvement réduit : la valeur affichée suit `valeur` quand elle change", () => {
    mouvementReduit(true);
    const { rerender, container } = render(<Compteur valeur={40} format="entier" />);
    expect(container.textContent).toContain("40");
    rerender(<Compteur valeur={12} format="entier" />);
    expect(container.querySelector("[aria-hidden]")?.textContent).toBe("12");
  });

  test("sans IntersectionObserver : valeur finale", () => {
    mouvementReduit(false);
    vi.stubGlobal("IntersectionObserver", undefined);
    const { container } = render(<Compteur valeur={7} format="entier" />);
    expect(container.querySelector("[aria-hidden]")?.textContent).toBe("7");
  });

  test("hors de l'écran : la valeur finale reste affichée (pas de 0 figé)", () => {
    mouvementReduit(false);
    class Inactif {
      observe() {}
      disconnect() {}
    }
    vi.stubGlobal("IntersectionObserver", Inactif);
    const { container, rerender } = render(<Compteur valeur={5} format="entier" />);
    expect(container.querySelector("[aria-hidden]")?.textContent).toBe("5");
    rerender(<Compteur valeur={9} format="entier" />);
    expect(container.querySelector("[aria-hidden]")?.textContent).toBe("9");
  });

  test("le texte pour lecteurs d'écran est personnalisable", () => {
    mouvementReduit(true);
    render(<Compteur valeur={-8.4} format="pct" libelleLecteur="mil : baisse moyenne prévue de 8,4 %" />);
    expect(screen.getByText("mil : baisse moyenne prévue de 8,4 %")).toBeInTheDocument();
  });
});
