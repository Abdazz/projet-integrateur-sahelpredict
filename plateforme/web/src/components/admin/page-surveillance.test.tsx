import { readFileSync } from "node:fs";
import { describe, expect, test } from "vitest";

const NBSP = " ";

/** Le texte fixe de la page de surveillance est un composant serveur asynchrone : contrôle sur la source. */
describe("page de surveillance", () => {
  test("phrase fixe avec espace insécable avant « ; »", () => {
    const source = readFileSync("src/app/(app)/admin/surveillance/page.tsx", "utf8");
    expect(source).toContain(`Les indicateurs portent sur les prévisions à 3 mois${NBSP}; un mois cible sans publication archivée`);
  });
  test("libellés des céréales de l'API transmis au rapport de qualité", () => {
    const source = readFileSync("src/app/(app)/admin/surveillance/page.tsx", "utf8");
    expect(source).toMatch(/const \{[^}]*\bcereales\b[^}]*\} = r\.data;/);
    expect(source).toContain("<RapportQualite rapport={rapport} cereales={cereales} />");
  });
  test("aucune espace ordinaire avant « : » ou « ; » dans les textes visibles des pages d'administration créées", () => {
    for (const f of ["src/app/(app)/admin/surveillance/page.tsx", "src/components/admin/journal/MessagesJournal.tsx"]) {
      const lignes = readFileSync(f, "utf8").split("\n").filter((l) => /[a-zé] [:;]\s/.test(l) && !/^\s*(\/\/|\/?\*)/.test(l) && !/\?|\(/.test(l.replace(/n&apos;/g, "")));
      expect(lignes, f).toEqual([]);
    }
  });
});
