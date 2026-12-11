import { beforeEach, describe, expect, test, vi } from "vitest";
import type { components } from "@/lib/api/types";

const PUT = vi.fn();
const DELETE = vi.fn();
vi.mock("@/lib/api/client", () => ({
  apiClient: { PUT: (...a: unknown[]) => PUT(...a), DELETE: (...a: unknown[]) => DELETE(...a) },
}));

import { MESSAGE_RESEAU } from "@/lib/api/erreurs";
import { MESSAGE_SERVEUR } from "@/lib/api/messages";
import { changerSuivi, compterRisquesSuivis, idsSuivis, phraseRisquesSuivis } from "./favoris";

type Ligne = components["schemas"]["LignePrevision"];

const reponse = (status: number, error?: unknown) => ({ response: { ok: status < 300, status }, error });

function ligne(market_id: number, alerte: boolean, cereale = "mil"): Ligne {
  return {
    alerte,
    borne_basse: 90,
    borne_haute: 110,
    cereale,
    cereale_libelle: cereale,
    dernier_prix: 100,
    horizon: 3,
    libelle_reference: "naïve corrigée",
    market_id,
    marche: `Marché ${market_id}`,
    mois_cible: "2026-12",
    mois_origine: "2026-09",
    motif_absence: null,
    prevision: 100,
    qualite: { figees_24m: 0, manquants_24m: 0, suspects_24m: 0 },
    reference: 99,
    region: "Nord",
    region_libelle: "Nord",
    selectionnee: false,
    variation_pct: alerte ? 12 : 1,
  };
}

beforeEach(() => {
  PUT.mockReset();
  DELETE.mockReset();
});

describe("changerSuivi", () => {
  test("suivre : PUT /favoris/{id} ; succès : aucun message", async () => {
    PUT.mockResolvedValue(reponse(200));
    expect(await changerSuivi(12, true)).toBeNull();
    expect(PUT).toHaveBeenCalledWith("/api/v1/favoris/{market_id}", { params: { path: { market_id: 12 } } });
    expect(DELETE).not.toHaveBeenCalled();
  });

  test("ne plus suivre : DELETE /favoris/{id}", async () => {
    DELETE.mockResolvedValue(reponse(204));
    expect(await changerSuivi(12, false)).toBeNull();
    expect(DELETE).toHaveBeenCalledWith("/api/v1/favoris/{market_id}", { params: { path: { market_id: 12 } } });
    expect(PUT).not.toHaveBeenCalled();
  });

  test("erreur : message de l'API tel quel ; 5xx : message générique ; réseau : message réseau", async () => {
    PUT.mockResolvedValueOnce(reponse(404, { detail: "Marché inconnu" }));
    expect(await changerSuivi(99, true)).toBe("Marché inconnu");
    PUT.mockResolvedValueOnce(reponse(500, { detail: "trace" }));
    expect(await changerSuivi(99, true)).toBe(MESSAGE_SERVEUR);
    DELETE.mockRejectedValueOnce(new TypeError("Failed to fetch"));
    expect(await changerSuivi(99, false)).toBe(MESSAGE_RESEAU);
  });
});

describe("marchés suivis et risques de hausse", () => {
  test("idsSuivis : identifiants des marchés suivis", () => {
    expect([...idsSuivis([{ market_id: 3 }, { market_id: 7 }])]).toEqual([3, 7]);
  });

  test("compterRisquesSuivis : seules les lignes en risque de hausse des marchés suivis", () => {
    const lignes = [ligne(1, true), ligne(1, true, "sorgho"), ligne(2, true), ligne(3, false)];
    expect(compterRisquesSuivis(lignes, new Set([1, 3]))).toBe(2);
    expect(compterRisquesSuivis(lignes, new Set())).toBe(0);
  });

  test("phrase : accords en nombre, espaces ordinaires (aucune ponctuation haute)", () => {
    expect(phraseRisquesSuivis(0, 1)).toBe("Aucun risque de hausse sur votre marché suivi");
    expect(phraseRisquesSuivis(0, 3)).toBe("Aucun risque de hausse sur vos 3 marchés suivis");
    expect(phraseRisquesSuivis(1, 1)).toBe("1 risque de hausse sur votre marché suivi");
    expect(phraseRisquesSuivis(4, 2)).toBe("4 risques de hausse sur vos 2 marchés suivis");
  });
});
