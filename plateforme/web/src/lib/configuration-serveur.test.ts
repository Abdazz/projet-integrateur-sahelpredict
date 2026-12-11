import { beforeEach, describe, expect, test, vi } from "vitest";

const GET = vi.fn();
const apiServeur = vi.fn(async (options?: unknown) => ({ options, GET: (...a: unknown[]) => GET(...a) }));
vi.mock("@/lib/api/serveur", () => ({ apiServeur: (o?: unknown) => apiServeur(o) }));

import { lireConfiguration } from "./configuration-serveur";

const CONFIG = {
  courriels_actifs: false,
  demande_acces_ouverte: false,
  message_courriels_desactives: "Les courriels ne sont pas encore en service.",
  message_demande_fermee: "Les demandes sont fermées.",
};

beforeEach(() => {
  GET.mockReset();
  apiServeur.mockClear();
});

describe("lireConfiguration", () => {
  test("lit la route publique sans rediriger vers la connexion", async () => {
    GET.mockResolvedValue({ response: { ok: true, status: 200 }, data: CONFIG });
    await expect(lireConfiguration()).resolves.toEqual(CONFIG);
    expect(apiServeur).toHaveBeenCalledWith({ redirigerSi401: false });
    expect(GET).toHaveBeenCalledWith("/api/v1/configuration");
  });
  test("une réponse en erreur remonte", async () => {
    GET.mockResolvedValue({ response: { ok: false, status: 500 }, data: undefined });
    await expect(lireConfiguration()).rejects.toThrow("HTTP 500");
  });
  test("une panne réseau remonte", async () => {
    GET.mockRejectedValue(new Error("fetch failed"));
    await expect(lireConfiguration()).rejects.toThrow("fetch failed");
  });
});
