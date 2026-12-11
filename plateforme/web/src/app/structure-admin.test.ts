import { existsSync, readdirSync, readFileSync, statSync } from "node:fs";
import { join } from "node:path";
import { describe, expect, test } from "vitest";

/** Garde-fous de structure de l'espace d'administration (protègent les pages ajoutées ensuite). */
const APP = join(process.cwd(), "src", "app"); // vitest est lancé depuis plateforme/web
const GROUPE_APP = join(APP, "(app)");
const ADMIN = join(GROUPE_APP, "admin");

function fichiers(dossier: string): string[] {
  return readdirSync(dossier).flatMap((nom) => {
    const chemin = join(dossier, nom);
    return statSync(chemin).isDirectory() ? fichiers(chemin) : [chemin];
  });
}

describe("espace d'administration : structure", () => {
  test("la mise en page de /admin appelle exigerAdministrateur", () => {
    expect(readFileSync(join(ADMIN, "layout.tsx"), "utf8")).toMatch(/await exigerAdministrateur\(\)/);
  });

  test("chaque page sous /admin appelle exigerAdministrateur (une mise en page n'est pas rejouée à chaque navigation)", () => {
    const pages = fichiers(ADMIN).filter((f) => /[/\\]page\.tsx$/.test(f));
    expect(pages.length).toBeGreaterThan(0);
    for (const page of pages) {
      expect(readFileSync(page, "utf8"), page).toMatch(/await exigerAdministrateur\(\)/);
    }
  });

  test("aucun loading.tsx sous (app) : le statut 404 doit partir avant le flux", () => {
    expect(existsSync(GROUPE_APP)).toBe(true);
    const chargements = fichiers(GROUPE_APP).filter((f) => /[/\\]loading\.(tsx|ts|jsx|js)$/.test(f));
    expect(chargements).toEqual([]);
  });
});
