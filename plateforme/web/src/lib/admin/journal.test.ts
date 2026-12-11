import { describe, expect, test } from "vitest";
import { adresseJournal, detailsLisibles, parametresJournal } from "./journal";

const lire = (q: string) => parametresJournal(new URLSearchParams(q));

describe("parametresJournal", () => {
  test("sans paramètre : page 1 seulement", () => {
    expect(lire("")).toEqual({ page: 1 });
  });
  test("page « 0 », négative ou illisible : 1", () => {
    expect(lire("page=0").page).toBe(1);
    expect(lire("page=-4").page).toBe(1);
    expect(lire("page=abc").page).toBe(1);
    expect(lire("page=3").page).toBe(3);
  });
  test("date mal écrite ou inexistante ignorée", () => {
    expect(lire("du=11/12/2026&au=2026-02-30")).toEqual({ page: 1 });
    expect(lire("du=2026-12-01&au=2026-12-11")).toEqual({ page: 1, du: "2026-12-01", au: "2026-12-11" });
  });
  test("action de forme invalide ignorée ; acteur rogné", () => {
    expect(lire("action=%3Cscript%3E").action).toBeUndefined();
    expect(lire("action=compte_valide&acteur=%20awa%20")).toEqual({ page: 1, action: "compte_valide", acteur: "awa" });
  });
});

describe("adresseJournal", () => {
  test("reconstruit l'adresse sans la page 1", () => {
    expect(adresseJournal({ page: 1 })).toBe("/admin/journal");
    expect(adresseJournal({ page: 2, action: "connexion_reussie", du: "2026-12-01" })).toBe(
      "/admin/journal?action=connexion_reussie&du=2026-12-01&page=2",
    );
  });
});

describe("detailsLisibles", () => {
  test("libellés français, valeurs lisibles, clé inconnue conservée", () => {
    expect(detailsLisibles({ motif: "identifiants", acquittement: true, prix_nouveaux: 120, inconnue: "x" })).toEqual([
      { cle: "motif", libelle: "Motif", valeur: "identifiants incorrects" },
      { cle: "acquittement", libelle: "Contrôles pris en connaissance", valeur: "oui" },
      { cle: "prix_nouveaux", libelle: "Prix nouveaux", valeur: "120" },
      { cle: "inconnue", libelle: "inconnue", valeur: "x" },
    ]);
  });
});
