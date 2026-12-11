import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, test, vi } from "vitest";

const post = vi.fn();
vi.mock("@/lib/api/client", () => ({ apiClient: { POST: (...a: unknown[]) => post(...a) } }));

import { FormulaireDesabonnement } from "./FormulaireDesabonnement";

beforeEach(() => {
  post.mockReset();
});

const BOUTON = { name: "Ne plus recevoir ces courriels" };

describe("FormulaireDesabonnement", () => {
  test("aucune requête au rendu ni au montage", async () => {
    render(<FormulaireDesabonnement jeton="abc" />);
    await new Promise((r) => setTimeout(r, 20));
    expect(post).not.toHaveBeenCalled();
    expect(screen.getByRole("button", BOUTON)).toBeEnabled();
  });

  test("clic : POST avec le jeton, message de l'API en statut", async () => {
    post.mockResolvedValue({ response: { ok: true, status: 200 }, data: { message: "Vous ne recevrez plus de courriel." } });
    render(<FormulaireDesabonnement jeton="abc" />);
    await userEvent.click(screen.getByRole("button", BOUTON));
    expect(post).toHaveBeenCalledTimes(1);
    expect(post).toHaveBeenCalledWith("/api/v1/notifications/desabonnement", { body: { jeton: "abc" } });
    expect(await screen.findByRole("status")).toHaveTextContent("Vous ne recevrez plus de courriel.");
    expect(screen.queryByRole("alert")).not.toBeInTheDocument();
    expect(screen.queryByRole("button", BOUTON)).not.toBeInTheDocument();
  });

  test("succès : l'introduction disparaît, le focus passe à la confirmation, le jeton quitte l'adresse", async () => {
    window.history.pushState(null, "", "/desabonnement?jeton=abc");
    post.mockResolvedValue({ response: { ok: true, status: 200 }, data: { message: "Fait." } });
    render(<FormulaireDesabonnement jeton="abc" />);
    expect(screen.getByText(/Rien ne change tant que vous/)).toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", BOUTON));
    await screen.findByRole("status");
    expect(screen.queryByText(/Rien ne change tant que vous/)).not.toBeInTheDocument();
    expect(screen.getByRole("heading", { level: 1 })).toHaveTextContent("Ne plus recevoir les courriels de publication");
    expect(document.activeElement).not.toBe(document.body);
    expect(document.activeElement).toContainElement(screen.getByRole("status"));
    expect(window.location.pathname + window.location.search).toBe("/desabonnement");
  });

  test("404 : message de l'API en alerte, le bouton reste disponible", async () => {
    post.mockResolvedValue({ response: { ok: false, status: 404 }, error: { detail: "Lien invalide ou expiré." } });
    render(<FormulaireDesabonnement jeton="vieux" />);
    await userEvent.click(screen.getByRole("button", BOUTON));
    expect(await screen.findByRole("alert")).toHaveTextContent("Lien invalide ou expiré.");
    expect(screen.queryByRole("status")).not.toBeInTheDocument();
    expect(screen.getByRole("button", BOUTON)).toBeEnabled();
  });

  test("429 : message de l'API en alerte", async () => {
    post.mockResolvedValue({ response: { ok: false, status: 429 }, error: { detail: "Trop de tentatives. Réessayez plus tard." } });
    render(<FormulaireDesabonnement jeton="abc" />);
    await userEvent.click(screen.getByRole("button", BOUTON));
    expect(await screen.findByRole("alert")).toHaveTextContent("Trop de tentatives");
  });

  test("panne réseau : message générique en alerte", async () => {
    post.mockRejectedValue(new TypeError("Failed to fetch"));
    render(<FormulaireDesabonnement jeton="abc" />);
    await userEvent.click(screen.getByRole("button", BOUTON));
    expect(await screen.findByRole("alert")).toHaveTextContent(/Connexion impossible/);
  });

  test("requête en cours : bouton occupé et désactivé, un seul envoi", async () => {
    post.mockReturnValue(new Promise(() => {}));
    render(<FormulaireDesabonnement jeton="abc" />);
    await userEvent.click(screen.getByRole("button", BOUTON));
    const b = await screen.findByRole("button");
    expect(b).toBeDisabled();
    expect(b).toHaveAttribute("aria-busy", "true");
    await waitFor(() => expect(post).toHaveBeenCalledTimes(1));
  });

  test("second envoi pendant la requête : ignoré", async () => {
    post.mockReturnValue(new Promise(() => {}));
    render(<FormulaireDesabonnement jeton="abc" />);
    const formulaire = screen.getByRole("button", BOUTON).closest("form")!;
    fireEvent.submit(formulaire);
    fireEvent.submit(formulaire);
    expect(post).toHaveBeenCalledTimes(1);
  });

  test("sans jeton : message exact, pas de bouton, aucune requête", () => {
    render(<FormulaireDesabonnement jeton={null} />);
    expect(screen.getByRole("alert")).toHaveTextContent("Lien incomplet : ouvrez le lien reçu par courriel.");
    expect(screen.queryByRole("button")).not.toBeInTheDocument();
    expect(post).not.toHaveBeenCalled();
  });
});
