import { render, screen } from "@testing-library/react";
import { describe, expect, test, vi } from "vitest";

let chemin = "/admin";
vi.mock("next/navigation", () => ({ usePathname: () => chemin }));

import { NavigationAdmin } from "./NavigationAdmin";

describe("NavigationAdmin", () => {
  test("cinq entrées dans l'ordre", () => {
    render(<NavigationAdmin />);
    const liens = screen.getAllByRole("link").map((a) => a.textContent);
    expect(liens).toEqual(["Vue d'ensemble", "Comptes", "Publications", "Surveillance", "Journal"]);
  });

  test("vue d'ensemble active seulement sur /admin", () => {
    chemin = "/admin";
    render(<NavigationAdmin />);
    expect(screen.getByRole("link", { name: "Vue d'ensemble" })).toHaveAttribute("aria-current", "page");
    expect(screen.getByRole("link", { name: "Comptes" })).not.toHaveAttribute("aria-current");
  });

  test("une sous-page active son entrée (détail d'une publication compris)", () => {
    chemin = "/admin/publications/12";
    render(<NavigationAdmin />);
    expect(screen.getByRole("link", { name: "Publications" })).toHaveAttribute("aria-current", "page");
    expect(screen.getByRole("link", { name: "Vue d'ensemble" })).not.toHaveAttribute("aria-current");
  });
});
