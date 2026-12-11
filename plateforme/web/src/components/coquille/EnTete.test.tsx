import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, test, vi } from "vitest";

vi.mock("next/navigation", () => ({
  usePathname: () => "/admin",
  useSearchParams: () => new URLSearchParams(),
  useRouter: () => ({ push: vi.fn(), replace: vi.fn(), refresh: vi.fn() }),
}));

import { EnTete } from "./EnTete";

const proprietes = { options: [], parDefaut: null, nom: "Awa Ouédraogo" };

describe("EnTete : entrée « Administration »", () => {
  test("absente pour un utilisateur", () => {
    render(<EnTete {...proprietes} estAdministrateur={false} />);
    expect(screen.queryByRole("link", { name: "Administration" })).toBeNull();
  });

  test("présente pour un administrateur, après « Méthode », vers /admin", () => {
    render(<EnTete {...proprietes} estAdministrateur />);
    const nav = screen.getByRole("navigation", { name: "Navigation principale" });
    const liens = Array.from(nav.querySelectorAll("a")).map((a) => a.textContent);
    expect(liens.indexOf("Administration")).toBe(liens.indexOf("Méthode") + 1);
    const lien = screen.getByRole("link", { name: "Administration" });
    expect(lien).toHaveAttribute("href", "/admin");
    expect(lien).toHaveAttribute("aria-current", "page");
  });

  test("menu replié : l'entrée suit la même règle", async () => {
    const { unmount } = render(<EnTete {...proprietes} estAdministrateur={false} />);
    await userEvent.click(screen.getByRole("button", { name: "Menu" }));
    const menu = screen.getByRole("navigation", { name: "Navigation principale (menu)" });
    expect(menu).not.toHaveTextContent("Administration");
    unmount();

    render(<EnTete {...proprietes} estAdministrateur />);
    await userEvent.click(screen.getByRole("button", { name: "Menu" }));
    expect(screen.getByRole("navigation", { name: "Navigation principale (menu)" })).toHaveTextContent("Administration");
  });

  test("« Suivi » pour tous, après « Régions », sans conserver ?reunion=", () => {
    render(<EnTete {...proprietes} estAdministrateur={false} />);
    const nav = screen.getByRole("navigation", { name: "Navigation principale" });
    const liens = Array.from(nav.querySelectorAll("a")).map((a) => a.textContent);
    expect(liens.indexOf("Suivi")).toBe(liens.indexOf("Régions") + 1);
    expect(screen.getByRole("link", { name: "Suivi" })).toHaveAttribute("href", "/suivi");
  });
});
