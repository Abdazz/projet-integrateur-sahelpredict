import { describe, expect, test } from "vitest";
import { cheminDeConnexion, estCheminPublic } from "./acces";

describe("estCheminPublic", () => {
  test.each([
    "/connexion",
    "/demande-acces",
    "/mot-de-passe-oublie",
    "/reinitialiser",
  ])("%s est public", (chemin) => {
    expect(estCheminPublic(chemin)).toBe(true);
  });

  test.each(["/", "/marches", "/reunions/2026-12", "/connexion-secrete", "/moi"])(
    "%s exige une session",
    (chemin) => {
      expect(estCheminPublic(chemin)).toBe(false);
    },
  );
});

describe("cheminDeConnexion", () => {
  test("la racine mène à /connexion sans paramètre", () => {
    expect(cheminDeConnexion("/")).toBe("/connexion");
  });
  test("conserve la page demandée dans « suite »", () => {
    expect(cheminDeConnexion("/reunions/2026-12?x=1")).toBe(
      "/connexion?suite=%2Freunions%2F2026-12%3Fx%3D1",
    );
  });
});
