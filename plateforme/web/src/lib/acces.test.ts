import { describe, expect, test } from "vitest";
import { cheminDeConnexion, estCheminPublic, suiteSure } from "./acces";

describe("estCheminPublic", () => {
  test.each([
    "/connexion",
    "/demande-acces",
    "/mot-de-passe-oublie",
    "/reinitialiser",
    "/desabonnement",
    "/mentions-legales",
    "/confidentialite",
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

describe("suiteSure", () => {
  test.each([
    ["/", "/"],
    ["/marches", "/marches"],
    ["/reunions/2026-12?x=1", "/reunions/2026-12?x=1"],
    ["/marches#carte", "/marches#carte"],
  ])("accepte le chemin interne %s", (entree, attendu) => {
    expect(suiteSure(entree)).toBe(attendu);
  });

  test.each([
    "https://exemple.org/piege",
    "http://exemple.org",
    "//exemple.org",
    "///exemple.org",
    "/\\exemple.org",
    "\\\\exemple.org",
    "javascript:alert(1)",
    "marches",
    "",
    "/ab\tc",
    "/\t/exemple.org",
    "/ab\nc",
    "/ab\u0000c",
    "/ab\u007fc",
  ])("rejette %j et revient à la racine", (entree) => {
    expect(suiteSure(entree)).toBe("/");
  });

  test("valeurs absentes ou multiples", () => {
    expect(suiteSure(undefined)).toBe("/");
    expect(suiteSure(null)).toBe("/");
    expect(suiteSure(["/a", "/b"])).toBe("/");
  });
});
