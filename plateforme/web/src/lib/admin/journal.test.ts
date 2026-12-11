import { describe, expect, test, vi } from "vitest";
import { adresseJournal, chargerJournal, detailsLisibles, parametresJournal } from "./journal";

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
      { cle: "acquittement", libelle: "Prise de connaissance des contrôles à examiner", valeur: "oui" },
      { cle: "prix_nouveaux", libelle: "Prix nouveaux", valeur: "120" },
      { cle: "inconnue", libelle: "inconnue", valeur: "x" },
    ]);
  });
});

describe("page : borne et lecture stricte", () => {
  test("page non strictement numérique : 1 (« 2abc », « 1e3 », « 2.5 »)", () => {
    expect(lire("page=2abc").page).toBe(1);
    expect(lire("page=1e3").page).toBe(1);
    expect(lire("page=2.5").page).toBe(1);
  });
  test("page démesurée bornée", () => {
    expect(lire("page=99999999999999999999").page).toBe(10_000);
  });
});

describe("detailsLisibles : origine", () => {
  test("ligne de commande et purge automatique ont un libellé lisible", () => {
    expect(detailsLisibles({ origine: "ligne_de_commande" })[0].valeur).toBe("ligne de commande");
    expect(detailsLisibles({ origine: "purge" })[0].valeur).toBe("purge automatique");
  });
});

describe("detailsLisibles : source", () => {
  test("hdx et fichier ont un libellé lisible", () => {
    expect(detailsLisibles({ source: "hdx" })[0].valeur).toBe("téléchargement depuis HDX");
    expect(detailsLisibles({ source: "fichier" })[0].valeur).toBe("fichier déposé");
  });
});

describe("chargerJournal", () => {
  const ok = { response: { status: 200 }, data: 1 };
  test("200 : une seule lecture, filtre conservé", async () => {
    const lire = vi.fn().mockResolvedValue(ok);
    const r = await chargerJournal(lire, { page: 1, action: "compte_valide" });
    expect(lire).toHaveBeenCalledTimes(1);
    expect(r.filtreIgnore).toBe(false);
    expect(r.parametres.action).toBe("compte_valide");
  });
  test("422 avec action : relecture sans l'action, autres filtres et page conservés", async () => {
    const lire = vi.fn().mockResolvedValueOnce({ response: { status: 422 } }).mockResolvedValueOnce(ok);
    const r = await chargerJournal(lire, { page: 2, action: "inconnue", acteur: "awa" });
    expect(lire).toHaveBeenCalledTimes(2);
    expect(lire.mock.calls[1][0]).toEqual({ page: 2, action: undefined, acteur: "awa" });
    expect(r.filtreIgnore).toBe(true);
    expect(r.lecture).toBe(ok);
  });
  test("422 sans action : pas de relecture", async () => {
    const lire = vi.fn().mockResolvedValue({ response: { status: 422 } });
    const r = await chargerJournal(lire, { page: 1 });
    expect(lire).toHaveBeenCalledTimes(1);
    expect(r.filtreIgnore).toBe(false);
  });
});
