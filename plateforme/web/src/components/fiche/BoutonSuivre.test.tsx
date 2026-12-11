import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, test, vi } from "vitest";

const PUT = vi.fn();
const DELETE = vi.fn();
const refresh = vi.fn();
vi.mock("@/lib/api/client", () => ({
  apiClient: { PUT: (...a: unknown[]) => PUT(...a), DELETE: (...a: unknown[]) => DELETE(...a) },
}));
vi.mock("next/navigation", () => ({ useRouter: () => ({ refresh }) }));

import { BoutonSuivre } from "./BoutonSuivre";

const ok = (status = 200) => ({ response: { ok: true, status } });
const chemin = { params: { path: { market_id: 12 } } };

beforeEach(() => {
  for (const f of [PUT, DELETE, refresh]) f.mockReset();
});

describe("BoutonSuivre", () => {
  test("non suivi : « Suivre ce marché », aria-pressed faux", () => {
    render(<BoutonSuivre marketId={12} suivi={false} />);
    const bouton = screen.getByRole("button", { name: "Suivre ce marché" });
    expect(bouton).toHaveAttribute("aria-pressed", "false");
  });

  test("suivi : « Ne plus suivre ce marché », aria-pressed vrai", () => {
    render(<BoutonSuivre marketId={12} suivi />);
    expect(screen.getByRole("button", { name: "Ne plus suivre ce marché" })).toHaveAttribute("aria-pressed", "true");
  });

  test("PUT puis DELETE : état basculé, rafraîchissement après chaque succès", async () => {
    PUT.mockResolvedValue(ok());
    DELETE.mockResolvedValue(ok(204));
    render(<BoutonSuivre marketId={12} suivi={false} />);

    await userEvent.click(screen.getByRole("button", { name: "Suivre ce marché" }));
    expect(PUT).toHaveBeenCalledWith("/api/v1/favoris/{market_id}", chemin);
    const suivi = screen.getByRole("button", { name: "Ne plus suivre ce marché" });
    expect(suivi).toHaveAttribute("aria-pressed", "true");
    await waitFor(() => expect(refresh).toHaveBeenCalledTimes(1));

    await userEvent.click(suivi);
    expect(DELETE).toHaveBeenCalledWith("/api/v1/favoris/{market_id}", chemin);
    expect(screen.getByRole("button", { name: "Suivre ce marché" })).toHaveAttribute("aria-pressed", "false");
    await waitFor(() => expect(refresh).toHaveBeenCalledTimes(2));
    expect(screen.queryByRole("alert")).not.toBeInTheDocument();
  });

  test("mise à jour optimiste annulée en cas d'erreur, message de l'API en alerte, pas de rafraîchissement", async () => {
    let resoudre: (v: unknown) => void = () => {};
    PUT.mockReturnValue(new Promise((r) => (resoudre = r)));
    render(<BoutonSuivre marketId={12} suivi={false} />);

    await userEvent.click(screen.getByRole("button", { name: "Suivre ce marché" }));
    // Optimiste : l'état change avant la réponse.
    expect(screen.getByRole("button", { name: "Ne plus suivre ce marché" })).toHaveAttribute("aria-pressed", "true");

    resoudre({ response: { ok: false, status: 404 }, error: { detail: "Marché inconnu" } });
    await waitFor(() => expect(screen.getByRole("alert")).toHaveTextContent("Marché inconnu"));
    expect(screen.getByRole("button", { name: "Suivre ce marché" })).toHaveAttribute("aria-pressed", "false");
    expect(refresh).not.toHaveBeenCalled();
  });

  test("panne réseau : retour à l'état initial et message réseau", async () => {
    DELETE.mockRejectedValue(new TypeError("Failed to fetch"));
    render(<BoutonSuivre marketId={12} suivi />);
    await userEvent.click(screen.getByRole("button", { name: "Ne plus suivre ce marché" }));
    await waitFor(() => expect(screen.getByRole("alert")).toHaveTextContent(/Connexion impossible/));
    expect(screen.getByRole("button", { name: "Ne plus suivre ce marché" })).toHaveAttribute("aria-pressed", "true");
  });

  test("un second clic pendant la requête est ignoré", async () => {
    PUT.mockReturnValue(new Promise(() => {}));
    render(<BoutonSuivre marketId={12} suivi={false} />);
    const bouton = screen.getByRole("button", { name: "Suivre ce marché" });
    await userEvent.click(bouton);
    await userEvent.click(bouton);
    expect(PUT).toHaveBeenCalledTimes(1);
    expect(DELETE).not.toHaveBeenCalled();
  });
});
