import { render, screen } from "@testing-library/react";
import { describe, expect, test } from "vitest";
import PageIntrouvableApplication from "@/app/(app)/not-found";
import PageIntrouvable from "@/app/not-found";

describe("Page introuvable (404)", () => {
  test("racine : titre, phrase et lien vers l'accueil, dans sa propre zone principale", () => {
    render(<PageIntrouvable />);
    const principal = screen.getByRole("main");
    expect(principal).toContainElement(screen.getByRole("heading", { level: 1, name: "Page introuvable" }));
    expect(screen.getByRole("link", { name: "Revenir à l'accueil" })).toHaveAttribute("href", "/");
  });

  test("dans la coquille : même contenu, sans second <main> (celui de la coquille)", () => {
    render(<PageIntrouvableApplication />);
    expect(screen.queryByRole("main")).toBeNull();
    expect(screen.getByRole("heading", { level: 1, name: "Page introuvable" })).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Revenir à l'accueil" })).toHaveAttribute("href", "/");
  });

  test("aucun mot sur l'administration : une page réservée ne se distingue pas d'une page absente", () => {
    const { container } = render(<PageIntrouvableApplication />);
    expect(container.textContent).not.toMatch(/admin|réserv|autoris|accès/i);
  });
});
