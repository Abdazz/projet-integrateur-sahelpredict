import { beforeEach, describe, expect, test, vi } from "vitest";
import type { components } from "@/lib/api/types";

const post = vi.fn();
vi.mock("@/lib/api/client", () => ({ apiClient: { POST: (...a: unknown[]) => post(...a) } }));

import {
  actionsPossibles,
  adresseComptes,
  creerCompte,
  creerLien,
  erreursCreation,
  lireParametres,
  MENTION_LIEN,
  suffixeNomAccessible,
} from "./comptes";

beforeEach(() => {
  post.mockReset();
});

type Compte = components["schemas"]["CompteAdmin"];

function compte(surcharge: Partial<Compte> = {}): Compte {
  return {
    id: 7,
    nom: "Awa Ouedraogo",
    courriel: "awa@exemple.org",
    organisation: "ONG",
    fonction: "Analyste",
    motif: "Suivi des prix",
    statut: "actif",
    statut_libelle: "Actif",
    role: "utilisateur",
    role_libelle: "Utilisateur",
    cree_le: "2026-12-01T10:00:00Z",
    valide_le: null,
    refuse_le: null,
    motif_refus: null,
    suppression_demandee_le: null,
    ...surcharge,
  };
}
const MOI = 1;

describe("actionsPossibles", () => {
  test("en attente : valider, refuser", () => {
    expect(actionsPossibles(compte({ statut: "en_attente" }), MOI)).toEqual(["valider", "refuser"]);
  });
  test("actif utilisateur : désactiver, promouvoir, nouveau lien", () => {
    expect(actionsPossibles(compte(), MOI)).toEqual(["desactiver", "promouvoir", "lien"]);
  });
  test("actif administrateur : désactiver, rétrograder, nouveau lien", () => {
    expect(actionsPossibles(compte({ role: "administrateur" }), MOI)).toEqual(["desactiver", "retrograder", "lien"]);
  });
  test("actif avec suppression demandée : supprimer en plus", () => {
    expect(actionsPossibles(compte({ suppression_demandee_le: "2026-12-05T08:00:00Z" }), MOI)).toEqual([
      "desactiver",
      "promouvoir",
      "lien",
      "supprimer",
    ]);
  });
  test("désactivé : réactiver, supprimer", () => {
    expect(actionsPossibles(compte({ statut: "desactive" }), MOI)).toEqual(["reactiver", "supprimer"]);
  });
  test("refusé : supprimer", () => {
    expect(actionsPossibles(compte({ statut: "refuse" }), MOI)).toEqual(["supprimer"]);
  });
  test("soi-même administrateur actif : aucune action", () => {
    expect(actionsPossibles(compte({ id: MOI, role: "administrateur" }), MOI)).toEqual([]);
  });
  test("soi-même avec suppression demandée : ni supprimer ni désactiver", () => {
    expect(
      actionsPossibles(compte({ id: MOI, role: "administrateur", suppression_demandee_le: "2026-12-05T08:00:00Z" }), MOI),
    ).toEqual([]);
  });
  test("statut inconnu : aucune action", () => {
    expect(actionsPossibles(compte({ statut: "autre" }), MOI)).toEqual([]);
  });
});

describe("lireParametres", () => {
  test("valeurs par défaut", () => {
    expect(lireParametres({})).toEqual({ statut: undefined, suppression: false, recherche: "", page: 1 });
  });
  test("statut valide, recherche nettoyée, page", () => {
    expect(lireParametres({ statut: "en_attente", recherche: "  awa ", page: "3" })).toEqual({
      statut: "en_attente",
      suppression: false,
      recherche: "awa",
      page: 3,
    });
  });
  test("valeurs invalides ignorées", () => {
    expect(lireParametres({ statut: "x", page: "-2", recherche: ["a", "b"] })).toEqual({
      statut: undefined,
      suppression: false,
      recherche: "a",
      page: 1,
    });
  });
  test("suppression_demandee=true prime sur le statut", () => {
    expect(lireParametres({ suppression_demandee: "true", statut: "actif" })).toMatchObject({
      statut: undefined,
      suppression: true,
    });
  });
  test("page plafonnée à 10 000", () => {
    expect(lireParametres({ page: "99999999999" }).page).toBe(10000);
  });
  test("recherche limitée à 200 caractères", () => {
    expect(lireParametres({ recherche: "a".repeat(300) }).recherche).toHaveLength(200);
  });
});

describe("adresseComptes", () => {
  test("sans critère", () => {
    expect(adresseComptes({ suppression: false, recherche: "", page: 1 })).toBe("/admin/comptes");
  });
  test("tous les critères, page 1 omise", () => {
    expect(adresseComptes({ statut: "actif", suppression: false, recherche: "é a", page: 1 })).toBe(
      "/admin/comptes?statut=actif&recherche=%C3%A9+a",
    );
  });
  test("suppression et page", () => {
    expect(adresseComptes({ suppression: true, recherche: "", page: 2 })).toBe(
      "/admin/comptes?suppression_demandee=true&page=2",
    );
  });
});

describe("création de compte et liens d'accès", () => {
  const VALIDE = { courriel: " Xavier@ONG.org ", nom: " Xavier ", organisation: "ONG", fonction: "Analyste", role: "utilisateur" as const };
  const LIEN = {
    compte: compte({ id: 9, nom: "Xavier", courriel: "xavier@ong.org" }),
    lien: "https://exemple.org/reinitialiser?jeton=abc",
    lien_expire_le: "2026-12-14T10:00:00Z",
    courriel_envoye: true,
  };

  test("erreursCreation : champs obligatoires et courriel plausible", () => {
    expect(erreursCreation({ ...VALIDE, courriel: "", nom: " ", organisation: "", fonction: "" })).toEqual({
      courriel: "Renseignez l'adresse de courriel.",
      nom: "Renseignez ce champ.",
      organisation: "Renseignez ce champ.",
      fonction: "Renseignez ce champ.",
    });
    expect(erreursCreation({ ...VALIDE, courriel: "pas-un-courriel" }).courriel).toBe(
      "Saisissez une adresse valide, par exemple prenom.nom@organisation.org.",
    );
    expect(erreursCreation(VALIDE)).toEqual({});
  });

  test("creerCompte : POST du corps nettoyé, lien renvoyé", async () => {
    post.mockResolvedValue({ response: { ok: true, status: 201 }, data: LIEN });
    expect(await creerCompte(VALIDE)).toEqual({ ok: true, lien: LIEN });
    expect(post).toHaveBeenCalledWith("/api/v1/admin/comptes", {
      body: { courriel: "Xavier@ONG.org", nom: "Xavier", organisation: "ONG", fonction: "Analyste", role: "utilisateur" },
    });
  });

  test("creerCompte : un 409 de l'API est rendu tel quel", async () => {
    post.mockResolvedValue({ response: { ok: false, status: 409 }, error: { detail: "Un compte existe déjà pour xavier@ong.org." } });
    expect(await creerCompte(VALIDE)).toEqual({ ok: false, message: "Un compte existe déjà pour xavier@ong.org." });
  });

  test("creerCompte : un 422 donne le premier message de l'API", async () => {
    post.mockResolvedValue({ response: { ok: false, status: 422 }, error: { detail: [{ msg: "Courriel invalide." }] } });
    expect(await creerCompte(VALIDE)).toEqual({ ok: false, message: "Courriel invalide." });
  });

  test("creerCompte : panne réseau", async () => {
    post.mockRejectedValue(new TypeError("fetch failed"));
    const r = await creerCompte(VALIDE);
    expect(r.ok).toBe(false);
    expect(r.ok ? "" : r.message).toMatch(/Connexion impossible/);
  });

  test("creerLien : POST sur le compte, lien renvoyé ; 409 rendu tel quel", async () => {
    post.mockResolvedValue({ response: { ok: true, status: 200 }, data: LIEN });
    expect(await creerLien(9)).toEqual({ ok: true, lien: LIEN });
    expect(post).toHaveBeenCalledWith("/api/v1/admin/comptes/{compte_id}/lien", { params: { path: { compte_id: 9 } } });
    post.mockResolvedValue({ response: { ok: false, status: 409 }, error: { detail: "Lien possible seulement pour un compte actif." } });
    expect(await creerLien(9)).toEqual({ ok: false, message: "Lien possible seulement pour un compte actif." });
  });

  test("mention du lien : typographie française", () => {
    expect(MENTION_LIEN).toBe(
      "Lien personnel, à usage unique, valable 72\u00a0heures\u00a0: transmettez-le à la personne par vos propres moyens.",
    );
    expect(suffixeNomAccessible("lien", "Bob")).toBe(" pour Bob");
  });
});
