import { afterEach, beforeEach, describe, expect, test, vi } from "vitest";

vi.mock("next/headers", () => ({
  cookies: async () => ({ toString: () => "sp_session=jeton-invalide" }),
  headers: async () => new Headers({ "x-chemin": "/carte?reunion=2026-12" }),
}));

import { apiServeur, siIndisponible } from "./serveur";

function reponse(statut: number, corps: unknown = {}): Response {
  return new Response(JSON.stringify(corps), { status: statut, headers: { "content-type": "application/json" } });
}

/** Erreur de contrôle de Next (redirect) : son `digest` commence par NEXT_REDIRECT et contient la cible. */
function digestDe(erreur: unknown): string {
  return String((erreur as { digest?: unknown }).digest ?? "");
}

describe("apiServeur : session expirée ou révoquée", () => {
  const fetchOrigine = globalThis.fetch;
  beforeEach(() => {
    globalThis.fetch = vi.fn(async () => reponse(401, { detail: "Session absente ou expirée" })) as typeof fetch;
  });
  afterEach(() => {
    globalThis.fetch = fetchOrigine;
  });

  test("un 401 redirige vers /connexion?suite=<page demandée>", async () => {
    const api = await apiServeur();
    const erreur = await api.GET("/api/v1/moi").then(
      () => null,
      (e: unknown) => e,
    );
    expect(digestDe(erreur)).toMatch(/^NEXT_REDIRECT/);
    expect(digestDe(erreur)).toContain("/connexion?suite=%2Fcarte%3Freunion%3D2026-12");
  });

  test("la redirection traverse .catch(siIndisponible) : elle n'est jamais avalée", async () => {
    const api = await apiServeur();
    await expect(api.GET("/api/v1/reunions").catch(siIndisponible)).rejects.toSatisfy(
      (e: unknown) => digestDe(e).startsWith("NEXT_REDIRECT"),
    );
  });

  test("sans redirection demandée, le 401 est rendu tel quel", async () => {
    const api = await apiServeur({ redirigerSi401: false });
    const r = await api.GET("/api/v1/moi");
    expect(r.response.status).toBe(401);
  });
});

describe("siIndisponible", () => {
  const fetchOrigine = globalThis.fetch;
  afterEach(() => {
    globalThis.fetch = fetchOrigine;
  });

  test("une panne réseau devient null (message « Service momentanément indisponible »)", async () => {
    globalThis.fetch = vi.fn(async () => {
      throw new TypeError("fetch failed");
    }) as typeof fetch;
    const api = await apiServeur();
    await expect(api.GET("/api/v1/reunions").catch(siIndisponible)).resolves.toBeNull();
  });

  test("une réponse 200 passe sans changement", async () => {
    globalThis.fetch = vi.fn(async () => reponse(200, [])) as typeof fetch;
    const api = await apiServeur();
    const r = await api.GET("/api/v1/reunions").catch(siIndisponible);
    expect(r?.data).toEqual([]);
  });
});
