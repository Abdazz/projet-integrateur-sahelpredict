import { render, screen } from "@testing-library/react";
import { beforeEach, describe, expect, test, vi } from "vitest";
import type { Configuration } from "@/lib/configuration-serveur";

const NBSP = " ";

const lireConfiguration = vi.fn<() => Promise<Configuration>>();
vi.mock("@/lib/configuration-serveur", () => ({ lireConfiguration: () => lireConfiguration() }));
vi.mock("next/navigation", () => ({ useRouter: () => ({ push: vi.fn(), replace: vi.fn(), refresh: vi.fn() }) }));

import PageConnexion from "./connexion/page";
import PageDemandeAcces from "./demande-acces/page";
import PageMotDePasseOublie from "./mot-de-passe-oublie/page";

const OUVERT: Configuration = {
  courriels_actifs: true,
  demande_acces_ouverte: true,
  message_courriels_desactives: null,
  message_demande_fermee: null,
};
const FERME: Configuration = {
  courriels_actifs: false,
  demande_acces_ouverte: false,
  message_courriels_desactives: "Message de l'API : courriels coupés.",
  message_demande_fermee: "Message de l'API : demandes fermées.",
};

beforeEach(() => {
  lireConfiguration.mockReset();
});

describe("/demande-acces", () => {
  test("ouverte : le formulaire reste affiché", async () => {
    lireConfiguration.mockResolvedValue(OUVERT);
    render(await PageDemandeAcces());
    expect(screen.getByRole("heading", { level: 1, name: "Demander un accès" })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /envoyer/i })).toBeInTheDocument();
    expect(screen.queryByText(/Message de l'API/)).toBeNull();
  });
  test("fermée : message de l'API en role=status, lien « Se connecter », aucun formulaire", async () => {
    lireConfiguration.mockResolvedValue(FERME);
    const { container } = render(await PageDemandeAcces());
    expect(screen.getByRole("heading", { level: 1, name: "Demander un accès" })).toBeInTheDocument();
    expect(screen.getByRole("status")).toHaveTextContent("Message de l'API : demandes fermées.");
    expect(screen.getByRole("link", { name: "Se connecter" })).toHaveAttribute("href", "/connexion");
    expect(container.querySelector("form")).toBeNull();
    expect(screen.queryByRole("button")).toBeNull();
  });
  test("fermée sans message : texte de repli, avec espace insécable avant « : »", async () => {
    lireConfiguration.mockResolvedValue({ ...FERME, message_demande_fermee: null });
    render(await PageDemandeAcces());
    expect(screen.getByRole("status").textContent).toContain(`fermées${NBSP}: l'accès se fait sur invitation`);
  });
  test("une panne de la configuration remonte", async () => {
    lireConfiguration.mockRejectedValue(new Error("indisponible"));
    await expect(PageDemandeAcces()).rejects.toThrow("indisponible");
  });
});

describe("/connexion", () => {
  const props = { searchParams: Promise.resolve({}) };
  test("ouverte : « Pas encore de compte ? Demander un accès »", async () => {
    lireConfiguration.mockResolvedValue(OUVERT);
    render(await PageConnexion(props));
    expect(screen.getByRole("link", { name: "Demander un accès" })).toHaveAttribute("href", "/demande-acces");
    expect(screen.queryByText(/Accès sur invitation/)).toBeNull();
  });
  test("fermée : remplacé par « Accès sur invitation de l'équipe SahelPredict. », formulaire conservé", async () => {
    lireConfiguration.mockResolvedValue(FERME);
    const { container } = render(await PageConnexion(props));
    expect(screen.getByText("Accès sur invitation de l'équipe SahelPredict.")).toBeInTheDocument();
    expect(screen.queryByRole("link", { name: "Demander un accès" })).toBeNull();
    expect(screen.queryByText(/Pas encore de compte/)).toBeNull();
    expect(container.querySelector("form")).not.toBeNull();
  });
});

describe("/mot-de-passe-oublie", () => {
  test("courriels en service : le formulaire reste affiché", async () => {
    lireConfiguration.mockResolvedValue(OUVERT);
    const { container } = render(await PageMotDePasseOublie());
    expect(container.querySelector("form")).not.toBeNull();
    expect(screen.queryByText(/Message de l'API/)).toBeNull();
  });
  test("courriels désactivés : message de l'API en role=status à la place du formulaire", async () => {
    lireConfiguration.mockResolvedValue(FERME);
    const { container } = render(await PageMotDePasseOublie());
    expect(screen.getByRole("heading", { level: 1, name: "Mot de passe oublié" })).toBeInTheDocument();
    expect(screen.getByRole("status")).toHaveTextContent("Message de l'API : courriels coupés.");
    expect(container.querySelector("form")).toBeNull();
    expect(screen.queryByRole("button")).toBeNull();
  });
  test("courriels désactivés sans message : texte de repli", async () => {
    lireConfiguration.mockResolvedValue({ ...FERME, message_courriels_desactives: null });
    render(await PageMotDePasseOublie());
    expect(screen.getByRole("status").textContent).toContain(`pas encore en service${NBSP}:`);
  });
});
