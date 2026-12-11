import { beforeEach, describe, expect, test, vi } from "vitest";
import type { components } from "@/lib/api/types";

type Compte = components["schemas"]["CompteSortie"];

const chargerMoi = vi.fn<() => Promise<Compte | null>>();
vi.mock("@/lib/moi-serveur", () => ({ chargerMoi: () => chargerMoi() }));

import { exigerAdministrateur } from "./admin-serveur";

function compte(role: string): Compte {
  return {
    courriel: "analyste@exemple.org",
    nom: "Awa Ouédraogo",
    organisation: "ONG",
    fonction: "Analyste",
    role,
    theme: "systeme",
    notifications_publication: false,
  };
}

/** Erreur de contrôle de Next levée par `notFound()` : son `digest` est NEXT_HTTP_ERROR_FALLBACK;404. */
function digestDe(erreur: unknown): string {
  return String((erreur as { digest?: unknown }).digest ?? "");
}

describe("exigerAdministrateur", () => {
  beforeEach(() => {
    chargerMoi.mockReset();
  });

  test("un utilisateur reçoit la page 404 (l'espace d'administration n'est pas révélé)", async () => {
    chargerMoi.mockResolvedValue(compte("utilisateur"));
    const erreur = await exigerAdministrateur().then(
      () => null,
      (e: unknown) => e,
    );
    expect(digestDe(erreur)).toBe("NEXT_HTTP_ERROR_FALLBACK;404");
  });

  test("sans compte (pas de session ou API injoignable) : 404 aussi", async () => {
    chargerMoi.mockResolvedValue(null);
    const erreur = await exigerAdministrateur().then(
      () => null,
      (e: unknown) => e,
    );
    expect(digestDe(erreur)).toBe("NEXT_HTTP_ERROR_FALLBACK;404");
  });

  test("un administrateur obtient son compte", async () => {
    const admin = compte("administrateur");
    chargerMoi.mockResolvedValue(admin);
    await expect(exigerAdministrateur()).resolves.toEqual(admin);
  });
});
