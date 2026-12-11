import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, test, vi } from "vitest";

const post = vi.fn();
vi.mock("@/lib/api/client", () => ({ apiClient: { POST: (...a: unknown[]) => post(...a) } }));

import { FormulaireConnexion } from "./FormulaireConnexion";
import { FormulaireDemande } from "./FormulaireDemande";
import { FormulaireOubli } from "./FormulaireOubli";
import { FormulaireReinitialisation } from "./FormulaireReinitialisation";

beforeEach(() => {
  post.mockReset();
  window.history.replaceState(null, "", "/");
});

/** Après un envoi invalide : le focus est sur un champ marqué invalide, dont l'erreur existe. */
function verifierFocusSurErreur() {
  const actif = document.activeElement as HTMLElement;
  expect(actif).toHaveAttribute("aria-invalid", "true");
  const ids = (actif.getAttribute("aria-describedby") ?? "").split(" ").filter(Boolean);
  expect(ids.length).toBeGreaterThan(0);
  for (const id of ids) expect(document.getElementById(id)).not.toBeNull();
  expect(document.getElementById(ids[ids.length - 1])).toHaveTextContent(/\S/);
}

describe("focus et annonce des erreurs de champ", () => {
  test.each([
    ["connexion", () => <FormulaireConnexion suite="/" />, "Se connecter", /2 champs à corriger/],
    ["demande", () => <FormulaireDemande />, "Envoyer la demande", /5 champs à corriger/],
    ["oubli", () => <FormulaireOubli />, "Envoyer le lien", /1 champ à corriger/],
  ])("%s : focus sur le premier champ invalide", async (_nom, rendu, bouton, annonce) => {
    window.history.replaceState(null, "", "/");
    render(rendu());
    await userEvent.click(screen.getByRole("button", { name: bouton }));
    verifierFocusSurErreur();
    expect(screen.getByText(annonce).closest("[aria-live]")).toHaveAttribute("aria-live", "polite");
  });

  test("réinitialisation : focus sur le premier champ invalide", async () => {
    window.history.replaceState(null, "", "/reinitialiser?jeton=abc");
    render(<FormulaireReinitialisation />);
    await userEvent.click(await screen.findByRole("button", { name: "Enregistrer le mot de passe" }));
    verifierFocusSurErreur();
    expect(screen.getByText(/2 champs à corriger/)).toBeInTheDocument();
  });
});

describe("réinitialisation : jeton", () => {
  test("lit le jeton, retire l'adresse visible, puis envoie le jeton", async () => {
    const espion = vi.spyOn(window.history, "replaceState");
    window.history.pushState(null, "", "/reinitialiser?jeton=secret123");
    post.mockResolvedValue({ response: { ok: true, status: 204 } });
    render(<FormulaireReinitialisation />);
    await screen.findByLabelText("Nouveau mot de passe");
    expect(espion).toHaveBeenCalledWith(null, "", "/reinitialiser");
    expect(window.location.search).toBe("");
    await userEvent.type(screen.getByLabelText("Nouveau mot de passe"), "phrase de passe longue");
    await userEvent.type(screen.getByLabelText("Confirmer le mot de passe"), "phrase de passe longue");
    await userEvent.click(screen.getByRole("button", { name: "Enregistrer le mot de passe" }));
    await screen.findByText("Mot de passe enregistré");
    expect(post.mock.calls[0][1].body).toEqual({ jeton: "secret123", mot_de_passe: "phrase de passe longue" });
    espion.mockRestore();
  });

  test("sans jeton : état de lien invalide avec renvoi vers « Mot de passe oublié »", async () => {
    render(<FormulaireReinitialisation />);
    expect(await screen.findByRole("alert")).toHaveTextContent("Lien invalide ou expiré.");
    expect(screen.getByRole("link", { name: /Mot de passe oublié/ })).toHaveAttribute("href", "/mot-de-passe-oublie");
    expect(screen.queryByText(/Toute session ouverte/)).not.toBeInTheDocument();
    expect(screen.queryByLabelText("Nouveau mot de passe")).not.toBeInTheDocument();
  });

  test("400 « Lien invalide ou expiré. » : lien mort", async () => {
    window.history.pushState(null, "", "/reinitialiser?jeton=vieux");
    post.mockResolvedValue({ response: { ok: false, status: 400 }, error: { detail: "Lien invalide ou expiré." } });
    render(<FormulaireReinitialisation />);
    await userEvent.type(await screen.findByLabelText("Nouveau mot de passe"), "phrase de passe longue");
    await userEvent.type(screen.getByLabelText("Confirmer le mot de passe"), "phrase de passe longue");
    await userEvent.click(screen.getByRole("button", { name: "Enregistrer le mot de passe" }));
    await waitFor(() => expect(screen.getByRole("link", { name: /Mot de passe oublié/ })).toBeInTheDocument());
    expect(screen.queryByLabelText("Nouveau mot de passe")).not.toBeInTheDocument();
  });

  test("autre 400 : message dans le formulaire, jeton conservé", async () => {
    window.history.pushState(null, "", "/reinitialiser?jeton=valide");
    post.mockResolvedValueOnce({ response: { ok: false, status: 400 }, error: { detail: "Mot de passe trop courant." } });
    post.mockResolvedValueOnce({ response: { ok: true, status: 204 } });
    render(<FormulaireReinitialisation />);
    await userEvent.type(await screen.findByLabelText("Nouveau mot de passe"), "phrase de passe longue");
    await userEvent.type(screen.getByLabelText("Confirmer le mot de passe"), "phrase de passe longue");
    await userEvent.click(screen.getByRole("button", { name: "Enregistrer le mot de passe" }));
    expect(await screen.findByText("Mot de passe trop courant.")).toBeInTheDocument();
    expect(screen.getByLabelText("Nouveau mot de passe")).toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: "Enregistrer le mot de passe" }));
    await screen.findByText("Mot de passe enregistré");
    expect(post.mock.calls[1][1].body.jeton).toBe("valide");
  });
});

describe("demande d'accès", () => {
  test("indique que tous les champs sont obligatoires", () => {
    render(<FormulaireDemande />);
    expect(screen.getByText("Tous les champs sont obligatoires.")).toBeInTheDocument();
  });
});
