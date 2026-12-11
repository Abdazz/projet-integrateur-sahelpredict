import { describe, expect, test } from "vitest";
import {
  introASurveiller,
  moisCourant,
  moisParDefaut,
  optionsReunion,
  reunionValide,
  trierASurveiller,
  type LigneTri,
} from "./reunion";

describe("moisParDefaut", () => {
  const publiees = ["2026-12", "2026-11", "2026-10"];
  test("le mois courant dès que l'API le sert (publié)", () => {
    expect(moisParDefaut(publiees, new Date("2026-12-11T10:00:00Z"), true)).toBe("2026-12");
  });
  test("le mois courant même sans publication, si l'API le sert (« données trop anciennes »)", () => {
    expect(moisParDefaut(publiees, new Date("2027-05-01T10:00:00Z"), true)).toBe("2027-05");
  });
  test("repli sur la plus récente publiée seulement si le mois courant répond 404", () => {
    expect(moisParDefaut(publiees, new Date("2027-05-01T10:00:00Z"), false)).toBe("2026-12");
  });
  test("aucune publication et mois courant absent : null", () => {
    expect(moisParDefaut([], new Date(), false)).toBeNull();
  });
});

describe("moisCourant", () => {
  test("mois UTC (heure de Ouagadougou)", () => {
    expect(moisCourant(new Date("2026-12-31T23:30:00Z"))).toBe("2026-12");
    expect(moisCourant(new Date("2027-01-01T00:10:00Z"))).toBe("2027-01");
  });
});

describe("optionsReunion", () => {
  test("le mois courant d'abord, « (mois en cours) », puis les réunions publiées sans doublon", () => {
    expect(optionsReunion(["2026-12", "2026-11"], "2027-05")).toEqual([
      { valeur: "2027-05", libelle: "mai 2027 (mois en cours)" },
      { valeur: "2026-12", libelle: "décembre 2026" },
      { valeur: "2026-11", libelle: "novembre 2026" },
    ]);
    expect(optionsReunion(["2026-12", "2026-11"], "2026-12").map((o) => o.libelle)).toEqual([
      "décembre 2026 (mois en cours)",
      "novembre 2026",
    ]);
  });
  test("mois courant indisponible : seulement les réunions publiées", () => {
    expect(optionsReunion(["2026-12"], null)).toEqual([{ valeur: "2026-12", libelle: "décembre 2026" }]);
  });
});

describe("reunionValide", () => {
  test("accepte AAAA-MM seulement", () => {
    expect(reunionValide("2026-12")).toBe(true);
    expect(reunionValide("2026-13")).toBe(false);
    expect(reunionValide("abc")).toBe(false);
    expect(reunionValide(undefined)).toBe(false);
  });
});

describe("trierASurveiller", () => {
  const l = (id: number, v: number | null, a: boolean): LigneTri & { market_id: number } => ({
    market_id: id,
    variation_pct: v,
    alerte: a,
  });
  test("risque de hausse d'abord, puis variation décroissante, sans prévision à la fin", () => {
    const tri = trierASurveiller([l(1, 3, false), l(2, null, false), l(3, 25, true), l(4, 9, false), l(5, 21, true)]);
    expect(tri.map((x) => x.market_id)).toEqual([3, 5, 4, 1, 2]);
  });
  test("ne modifie pas le tableau d'origine", () => {
    const src = [l(1, 1, false), l(2, 2, false)];
    trierASurveiller(src);
    expect(src.map((x) => x.market_id)).toEqual([1, 2]);
  });
});

describe("introASurveiller", () => {
  const rows = (...v: (number | null)[]) => v.map((variation_pct) => ({ variation_pct }));
  test("aucune alerte, hausses présentes", () => {
    expect(introASurveiller(0, rows(5, 3, 1, 0, -1, -2, -3, -4))).toBe(
      "Aucun risque de hausse ce mois-ci. Voici les 8 prévisions les plus élevées.",
    );
  });
  test("aucune alerte et aucune hausse notable (toutes sous +2 %)", () => {
    const t = introASurveiller(0, rows(1.5, 0.2, -0.1, -3, -4, -5, -6, -8));
    expect(t).toBe(
      "Aucun risque de hausse ce mois-ci. Voici les 8 prévisions les plus élevées (aucune hausse notable).",
    );
    expect(t).not.toContain("hausses prévues");
  });
  test("plus d'alertes que de lignes affichées", () => {
    expect(introASurveiller(12, rows(30, 28, 27, 26, 25, 24, 23, 22))).toBe(
      "12 risques de hausse\u00a0; voici les 8 plus marqués.",
    );
  });
  test("alertes dans les lignes affichées", () => {
    expect(introASurveiller(3, rows(30, 28, 27, 4, 3, 2, 1, 0))).toBe(
      "3 risques de hausse, puis les prévisions les plus élevées.",
    );
    expect(introASurveiller(1, rows(30, 4, 3, 2, 1, 0, -1, -2))).toBe(
      "1 risque de hausse, puis les prévisions les plus élevées.",
    );
  });
});
