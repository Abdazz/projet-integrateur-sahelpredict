import { readFileSync } from "node:fs";
import { describe, expect, test } from "vitest";

const NBSP = " ";

/**
 * Typographie française des textes visibles corrigés à la revue finale du lot 2 (pages serveur asynchrones ou
 * textes rendus sous condition) : contrôle sur la source, une espace insécable avant « : ; % ».
 */
describe("typographie des textes visibles du lot 2", () => {
  const source = (f: string) => readFileSync(f, "utf8");

  test("page des comptes hors limite : espace insécable avant « : »", () => {
    expect(source("src/app/(app)/admin/comptes/page.tsx")).toContain(`n&apos;existe pas${NBSP}: il n&apos;y a que`);
  });

  test("page de suivi : seuil de l'événement lu dans la réponse de l'API, jamais codé en dur", () => {
    const page = source("src/app/(app)/suivi/page.tsx");
    expect(page).toContain("<ExplicationMois seuilPct={s.seuil_evenement_pct} />");
    expect(page).not.toMatch(/plus de 20/);
  });

  test("tableaux : « 80 % » avec une espace insécable", () => {
    expect(source("src/components/suivi/TableMesures.tsx")).toContain(`Couverture de l'intervalle à 80${NBSP}%`);
    const tableau = source("src/components/liste/TableauPrevisions.tsx");
    expect(tableau).not.toContain("Intervalle à 80 %");
    expect(tableau).toContain(`Intervalle à 80${NBSP}%`);
  });

  test("confirmation de retrait du rôle et méthode", () => {
    expect(source("src/components/admin/comptes/TableauComptes.tsx")).toContain("redeviendra utilisateur${NBSP}: l'accès");
    expect(source("src/components/methode/ContenuMethode.tsx")).toContain(`de plus de \${cible}${NBSP}%`);
  });

  test("aucune espace ordinaire avant « % » ni à l'intérieur des guillemets dans ces fichiers", () => {
    for (const f of [
      "src/app/(app)/admin/comptes/page.tsx",
      "src/app/(app)/suivi/page.tsx",
      "src/components/suivi/TableMesures.tsx",
      "src/components/suivi/ExplicationMois.tsx",
      "src/components/liste/TableauPrevisions.tsx",
      "src/components/admin/comptes/TableauComptes.tsx",
      "src/components/methode/ContenuMethode.tsx",
      "src/lib/format.ts",
    ]) {
      const lignes = source(f)
        .split("\n")
        .filter((l) => !/^\s*(\/\/|\/?\*|\{\/\*)/.test(l))
        .filter((l) => /[\w}] %|« | »/.test(l));
      expect(lignes, f).toEqual([]);
    }
  });
});
