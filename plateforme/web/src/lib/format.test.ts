import { describe, expect, test } from "vitest";
import { formatDateHeure, formatMois, formatNombre, formatPct } from "./format";

const NBSP = " ";
const FINE = " ";

describe("formatNombre", () => {
  test("virgule décimale, une décimale par défaut", () => {
    expect(formatNombre(12.34)).toBe("12,3");
    expect(formatNombre(5)).toBe("5,0");
  });
  test("espace fine insécable pour les milliers", () => {
    expect(formatNombre(1234567.89, 2)).toBe(`1${FINE}234${FINE}567,89`);
    expect(formatNombre(1234, 0)).toBe(`1${FINE}234`);
  });
  test("nombres négatifs", () => {
    expect(formatNombre(-3, 1)).toBe("-3,0");
  });
});

describe("formatPct", () => {
  test("signe explicite et espace insécable avant %", () => {
    expect(formatPct(12.34)).toBe(`+12,3${NBSP}%`);
    expect(formatPct(-3)).toBe(`-3,0${NBSP}%`);
  });
  test("zéro sans signe, y compris après arrondi", () => {
    expect(formatPct(0)).toBe(`0,0${NBSP}%`);
    expect(formatPct(0.04)).toBe(`0,0${NBSP}%`);
    expect(formatPct(-0.04)).toBe(`0,0${NBSP}%`);
  });
});

describe("formatMois", () => {
  test("mois en toutes lettres", () => {
    expect(formatMois("2026-12")).toBe("décembre 2026");
    expect(formatMois("2026-02")).toBe("février 2026");
    expect(formatMois("2025-08")).toBe("août 2025");
  });
  test("refuse un format invalide", () => {
    expect(() => formatMois("2026-13" as never)).toThrow();
  });
});

describe("formatDateHeure", () => {
  test("date en toutes lettres et heure de Ouagadougou (UTC), « 14 h 05 » avec espaces insécables", () => {
    expect(formatDateHeure("2026-12-11T14:05:09.123456Z")).toBe(`11 décembre 2026 à 14${NBSP}h${NBSP}05`);
    expect(formatDateHeure("2026-01-02T08:00:00+00:00")).toBe(`2 janvier 2026 à 8${NBSP}h${NBSP}00`);
  });
  test("un instant donné avec un décalage est ramené à l'heure de Ouagadougou", () => {
    expect(formatDateHeure("2026-12-11T01:30:00+02:00")).toBe(`10 décembre 2026 à 23${NBSP}h${NBSP}30`);
  });
});
