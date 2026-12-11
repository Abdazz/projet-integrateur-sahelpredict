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
// Libellé d'action qui change : pas d'aria-pressed (APG : le nom d'un bouton bascule ne change pas) ; l'étoile pleine
// signale visuellement l'état « suivi ».
const etoilePleine = (b: HTMLElement) => (b.querySelector("svg")?.getAttribute("class") ?? "").split(/\s+/).includes("fill-current");
function suivi(nom: "Suivre ce marché" | "Ne plus suivre ce marché") {
  const b = screen.getByRole("button", { name: nom });
  expect(b).not.toHaveAttribute("aria-pressed");
  expect(etoilePleine(b)).toBe(nom === "Ne plus suivre ce marché");
  return b;
}

beforeEach(() => {
  for (const f of [PUT, DELETE, refresh]) f.mockReset();
});

describe("BoutonSuivre", () => {
  test("non suivi : « Suivre ce marché », étoile vide, sans aria-pressed", () => {
    render(<BoutonSuivre marketId={12} suivi={false} />);
    suivi("Suivre ce marché");
  });

  test("suivi : « Ne plus suivre ce marché », étoile pleine, sans aria-pressed", () => {
    render(<BoutonSuivre marketId={12} suivi />);
    suivi("Ne plus suivre ce marché");
  });

  test("PUT puis DELETE : état basculé, rafraîchissement après chaque succès", async () => {
    PUT.mockResolvedValue(ok());
    DELETE.mockResolvedValue(ok(204));
    render(<BoutonSuivre marketId={12} suivi={false} />);

    await userEvent.click(screen.getByRole("button", { name: "Suivre ce marché" }));
    expect(PUT).toHaveBeenCalledWith("/api/v1/favoris/{market_id}", chemin);
    const bouton = suivi("Ne plus suivre ce marché");
    await waitFor(() => expect(refresh).toHaveBeenCalledTimes(1));

    await userEvent.click(bouton);
    expect(DELETE).toHaveBeenCalledWith("/api/v1/favoris/{market_id}", chemin);
    suivi("Suivre ce marché");
    await waitFor(() => expect(refresh).toHaveBeenCalledTimes(2));
    expect(screen.queryByRole("alert")).not.toBeInTheDocument();
  });

  test("mise à jour optimiste annulée en cas d'erreur, message de l'API en alerte, pas de rafraîchissement", async () => {
    let resoudre: (v: unknown) => void = () => {};
    PUT.mockReturnValue(new Promise((r) => (resoudre = r)));
    render(<BoutonSuivre marketId={12} suivi={false} />);

    await userEvent.click(screen.getByRole("button", { name: "Suivre ce marché" }));
    // Optimiste : l'état change avant la réponse.
    suivi("Ne plus suivre ce marché");

    resoudre({ response: { ok: false, status: 404 }, error: { detail: "Marché inconnu" } });
    await waitFor(() => expect(screen.getByRole("alert")).toHaveTextContent("Marché inconnu"));
    suivi("Suivre ce marché");
    expect(refresh).not.toHaveBeenCalled();
  });

  test("panne réseau : retour à l'état initial et message réseau", async () => {
    DELETE.mockRejectedValue(new TypeError("Failed to fetch"));
    render(<BoutonSuivre marketId={12} suivi />);
    await userEvent.click(screen.getByRole("button", { name: "Ne plus suivre ce marché" }));
    await waitFor(() => expect(screen.getByRole("alert")).toHaveTextContent(/Connexion impossible/));
    suivi("Ne plus suivre ce marché");
  });

  test("un second clic pendant la requête est ignoré", async () => {
    PUT.mockReturnValue(new Promise(() => {}));
    render(<BoutonSuivre marketId={12} suivi={false} />);
    const bouton = screen.getByRole("button", { name: "Suivre ce marché" });
    await userEvent.click(bouton);
    expect(screen.getByRole("button")).toHaveAttribute("aria-busy", "true");
    await userEvent.click(screen.getByRole("button"));
    expect(PUT).toHaveBeenCalledTimes(1);
    expect(DELETE).not.toHaveBeenCalled();
  });

  test("reste occupé (aria-busy) tant que le rafraîchissement est en cours, puis se libère", async () => {
    let finir: () => void = () => {};
    refresh.mockReturnValue(new Promise<void>((r) => (finir = r)));
    PUT.mockResolvedValue(ok());
    render(<BoutonSuivre marketId={12} suivi={false} />);
    await userEvent.click(screen.getByRole("button", { name: "Suivre ce marché" }));
    await waitFor(() => expect(refresh).toHaveBeenCalledTimes(1));
    // Requête terminée, rafraîchissement en attente : toujours occupé, un clic est ignoré.
    const bouton = screen.getByRole("button", { name: "Ne plus suivre ce marché" });
    expect(bouton).toHaveAttribute("aria-busy", "true");
    await userEvent.click(bouton);
    expect(DELETE).not.toHaveBeenCalled();
    finir();
    await waitFor(() => expect(screen.getByRole("button")).toHaveAttribute("aria-busy", "false"));
  });
});
