import { describe, expect, it } from "vitest";
import type { components } from "@/lib/api/types";
import {
  actionClic,
  cerealesDisponibles,
  entitesMarches,
  glypheClair,
  hrefMarche,
  nomIcone,
  nombreRisques,
  resumeCarte,
  versGeoJSON,
  type Palette,
} from "./carte";
import { GLYPHE_CLAIR } from "@/components/carte/MarqueurLegende";

type Ligne = components["schemas"]["LignePrevision"];
type Marche = components["schemas"]["MarcheSortie"];

const marche = (id: number, nom: string): Marche => ({
  market_id: id,
  nom,
  region: "Centre",
  region_libelle: "Centre",
  latitude: 12 + id / 10,
  longitude: -1 - id / 10,
});

const ligne = (id: number, cereale: string, variation: number | null, alerte = false): Ligne =>
  ({
    market_id: id,
    marche: `M${id}`,
    region: "Centre",
    region_libelle: "Centre",
    cereale,
    cereale_libelle: cereale === "mil" ? "Mil" : cereale === "mais" ? "Maïs blanc" : "Sorgho blanc",
    variation_pct: variation,
    alerte,
    prevision: variation === null ? null : 200,
    dernier_prix: 190,
    borne_basse: null,
    borne_haute: null,
    reference: null,
    libelle_reference: "naïve corrigée",
    motif_absence: variation === null ? "Prix figés" : null,
    horizon: 3,
    mois_origine: "2026-09",
    mois_cible: "2026-12",
    qualite: { figees_24m: 0, manquants_24m: 0, suspects_24m: 0 },
    selectionnee: false,
  }) as Ligne;

const palette: Palette = {
  fond: "#ffffff",
  surface: "#f4f5fa",
  bordure: "#d5d8e6",
  bordureForte: "#8c91a8",
  texte: "#1b1f33",
  marque: "#2e3a87",
  baisse: "#8a949b",
  stable: "#c9ced2",
  hausse: "#ebcb8b",
  alerte: "#a63a1e",
};

describe("cerealesDisponibles", () => {
  it("met le mil d'abord et garde les libellés de l'API", () => {
    const r = cerealesDisponibles([ligne(1, "mais", 1), ligne(1, "sorgho", 1), ligne(1, "mil", 1), ligne(2, "mil", 1)]);
    expect(r).toEqual([
      { code: "mil", libelle: "Mil" },
      { code: "sorgho", libelle: "Sorgho blanc" },
      { code: "mais", libelle: "Maïs blanc" },
    ]);
  });
});

describe("entitesMarches", () => {
  const marches = [marche(1, "A"), marche(2, "B"), marche(3, "C"), marche(4, "D")];
  const lignes = [ligne(1, "mil", 12, true), ligne(2, "mil", -5), ligne(3, "mil", null), ligne(1, "mais", 0.5)];
  const e = entitesMarches(marches, lignes, "mil");

  it("joint par identifiant de marché et par céréale", () => {
    expect(e.map((x) => x.classe)).toEqual(["alerte", "baisse", "aucune", "aucune"]);
    expect(e.map((x) => x.sens)).toEqual(["▲", "▼", null, null]);
    expect(e[3].ligne).toBeNull();
  });
  it("compte les risques de hausse", () => {
    expect(nombreRisques(e)).toBe(1);
  });
  it("change de céréale sans mélanger les lignes", () => {
    const m = entitesMarches(marches, lignes, "mais");
    expect(m[0].classe).toBe("stable");
    expect(m[0].sens).toBe("●");
    expect(m[1].classe).toBe("aucune");
  });
  it("résume la carte pour les lecteurs d'écran", () => {
    expect(resumeCarte(e, "mil")).toBe(
      "Carte de 4 marchés du Burkina Faso, mil : 1 risque de hausse, 2 sans prévision. La liste des marchés est disponible sous la carte.",
    );
  });
});

describe("versGeoJSON", () => {
  it("produit un point par marché, coordonnées lon puis lat, icône lisible", () => {
    const e = entitesMarches([marche(1, "A"), marche(2, "B")], [ligne(1, "mil", 12, true), ligne(2, "mil", 5)], "mil");
    const fc = versGeoJSON(e, palette);
    expect(fc.features).toHaveLength(2);
    expect(fc.features[0].geometry.coordinates).toEqual([-1.1, 12.1]);
    expect(fc.features[0].properties).toMatchObject({ id: 1, classe: "alerte", alerte: true, icone: "sens-haut-claire" });
    expect(fc.features[1].properties).toMatchObject({ classe: "hausse", icone: "sens-haut-sombre" });
  });
  it("utilise l'icône vide sans prévision", () => {
    const fc = versGeoJSON(entitesMarches([marche(1, "A")], [], "mil"), palette);
    expect(fc.features[0].properties.icone).toBe("aucune");
  });
});

describe("outils", () => {
  it("glyphe clair sur les fonds foncés seulement", () => {
    expect(glypheClair("#a63a1e")).toBe(true);
    expect(glypheClair("#e0745a")).toBe(false);
    expect(glypheClair("#8a949b")).toBe(false);
  });
  it("décide du clic : naviguer à la souris, épingler au toucher, fermer dans le vide", () => {
    expect(actionClic(7, true, "2026-11")).toEqual({ type: "naviguer", href: "/marches/7?reunion=2026-11" });
    expect(actionClic(7, false, "2026-11")).toEqual({ type: "epingler", id: 7 });
    expect(actionClic(null, true, "2026-11")).toEqual({ type: "fermer" });
  });
  it("résume l'aperçu compact sans renvoyer à une liste", () => {
    const e = entitesMarches([marche(1, "A")], [ligne(1, "mil", 12, true)], "mil");
    const texte = resumeCarte(e, "mil", true);
    expect(texte).toBe("Aperçu de la carte\u00a0: 1 marché du Burkina Faso, mil\u00a0: 1 risque de hausse\u00a0; ouvrir la carte complète");
    expect(texte).not.toMatch(/liste/);
  });
  it("garde le libellé de l'API tel quel dans le résumé", () => {
    const e = entitesMarches([marche(1, "A")], [ligne(1, "mais", 1)], "mais");
    expect(resumeCarte(e, "maïs blanc")).toContain("maïs blanc\u00a0: aucun risque de hausse");
  });
  it("nomme les icônes", () => {
    expect(nomIcone("▼", false)).toBe("sens-bas-sombre");
    expect(nomIcone(null, true)).toBe("aucune");
  });
  it("hrefMarche conserve la réunion valide", () => {
    expect(hrefMarche(7, "2026-11")).toBe("/marches/7?reunion=2026-11");
    expect(hrefMarche(7, "abc")).toBe("/marches/7");
    expect(hrefMarche(7, null)).toBe("/marches/7");
  });
});

describe("légende et carte partagent le même dessin", () => {
  const claires = { alerte: "#a63a1e", hausse: "#ebcb8b", baisse: "#8a949b", stable: "#c9ced2" } as const;
  const sombres = { alerte: "#e0745a", hausse: "#c9a766", baisse: "#8a949b", stable: "#4a5160" } as const;
  it("le glyphe de la légende a la teinte que la carte choisit, dans les deux thèmes", () => {
    for (const k of Object.keys(claires) as (keyof typeof claires)[]) {
      expect(GLYPHE_CLAIR[k].clair, `${k} clair`).toBe(glypheClair(claires[k]));
      expect(GLYPHE_CLAIR[k].sombre, `${k} sombre`).toBe(glypheClair(sombres[k]));
    }
  });
});
