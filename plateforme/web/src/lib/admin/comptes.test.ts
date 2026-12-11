import { describe, expect, test } from "vitest";
import type { components } from "@/lib/api/types";
import { actionsPossibles, adresseComptes, lireParametres } from "./comptes";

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
  test("actif utilisateur : désactiver, promouvoir", () => {
    expect(actionsPossibles(compte(), MOI)).toEqual(["desactiver", "promouvoir"]);
  });
  test("actif administrateur : désactiver, rétrograder", () => {
    expect(actionsPossibles(compte({ role: "administrateur" }), MOI)).toEqual(["desactiver", "retrograder"]);
  });
  test("actif avec suppression demandée : supprimer en plus", () => {
    expect(actionsPossibles(compte({ suppression_demandee_le: "2026-12-05T08:00:00Z" }), MOI)).toEqual([
      "desactiver",
      "promouvoir",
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
