import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, test, vi } from "vitest";
import { BoutonTheme } from "./BoutonTheme";
import { FournisseurTheme } from "./FournisseurTheme";

const patch = vi.fn().mockResolvedValue({ data: {}, response: { ok: true } });
vi.mock("@/lib/api/client", () => ({
  apiClient: { PATCH: (...args: unknown[]) => patch(...args) },
}));

function rendre(theme: "light" | "dark" = "light") {
  window.localStorage.setItem("theme", theme);
  return render(
    <FournisseurTheme>
      <BoutonTheme />
    </FournisseurTheme>,
  );
}

describe("BoutonTheme", () => {
  beforeEach(() => patch.mockClear());

  test("le bouton bascule le thème et dit ce qu'il fera", async () => {
    const user = userEvent.setup();
    rendre("light");

    const bouton = await screen.findByRole("button", {
      name: "Passer en mode sombre",
    });
    await user.click(bouton);

    await waitFor(() =>
      expect(document.documentElement).toHaveClass("dark"),
    );
    expect(
      screen.getByRole("button", { name: "Passer en mode clair" }),
    ).toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: "Passer en mode clair" }));
    await waitFor(() =>
      expect(document.documentElement).not.toHaveClass("dark"),
    );
    expect(
      screen.getByRole("button", { name: "Passer en mode sombre" }),
    ).toBeInTheDocument();
  });

  test("enregistre le choix dans le profil", async () => {
    const user = userEvent.setup();
    rendre("light");
    await user.click(
      await screen.findByRole("button", { name: "Passer en mode sombre" }),
    );
    await waitFor(() => expect(patch).toHaveBeenCalledTimes(1));
    expect(patch).toHaveBeenCalledWith("/api/v1/moi", {
      body: { theme: "sombre" },
    });
  });

  test("un échec de l'enregistrement ne bloque pas le bouton", async () => {
    patch.mockRejectedValueOnce(new Error("hors ligne"));
    const user = userEvent.setup();
    rendre("light");
    await user.click(
      await screen.findByRole("button", { name: "Passer en mode sombre" }),
    );
    await waitFor(() => expect(document.documentElement).toHaveClass("dark"));
  });
});
