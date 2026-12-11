import { render, screen, within } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import type { components } from "@/lib/api/types";
import { entitesMarches } from "@/lib/carte";
import { InfoBulleMarche } from "./InfoBulleMarche";
import { ListeMarches } from "./ListeMarches";

type Ligne = components["schemas"]["LignePrevision"];
type Marche = components["schemas"]["MarcheSortie"];

const marche = (id: number, nom: string): Marche => ({
  market_id: id,
  nom,
  region: "Centre",
  region_libelle: "Centre",
  latitude: 12,
  longitude: -1,
});

const ligne = (id: number, variation: number | null, alerte = false): Ligne =>
  ({
    market_id: id,
    marche: `M${id}`,
    region: "Centre",
    region_libelle: "Centre",
    cereale: "mil",
    cereale_libelle: "mil",
    variation_pct: variation,
    alerte,
    prevision: variation === null ? null : 260,
    dernier_prix: 240,
    borne_basse: variation === null ? null : 200,
    borne_haute: variation === null ? null : 330,
    reference: variation === null ? null : 250,
    libelle_reference: "naïve corrigée",
    motif_absence: variation === null ? "Prix figés" : null,
    horizon: 3,
    mois_origine: "2026-09",
    mois_cible: "2026-12",
    qualite: { figees_24m: 0, manquants_24m: 0, suspects_24m: 0 },
    selectionnee: false,
  }) as Ligne;

const marches = [marche(1, "Kaya"), marche(2, "Dori"), marche(3, "Boromo")];
const entites = entitesMarches(marches, [ligne(1, 12, true), ligne(2, null)], "mil");

describe("InfoBulleMarche", () => {
  it("donne le marché, le dernier prix, la prévision, l'intervalle et l'autre méthode", () => {
    render(<InfoBulleMarche entite={entites[0]} libelleCereale="mil" etat="modele" />);
    expect(screen.getByText("Kaya")).toBeInTheDocument();
    expect(screen.getByText(/Centre · mil/)).toBeInTheDocument();
    expect(screen.getByText(/Dernier prix\s*: 240 FCFA\/kg/)).toBeInTheDocument();
    expect(screen.getByText(/Prévu 260 FCFA\/kg \(intervalle à 80\s*%\s*: 200 à 330\), autre méthode \(naïve corrigée\)\s*: 250/)).toBeInTheDocument();
    expect(screen.getByText(/risque de hausse/)).toBeInTheDocument();
    expect(screen.queryByText("règle de référence")).not.toBeInTheDocument();
    expect(screen.queryByRole("link")).not.toBeInTheDocument();
  });
  it("étiquette la valeur en mode référence", () => {
    render(<InfoBulleMarche entite={entites[0]} libelleCereale="mil" etat="reference" />);
    expect(screen.getByText("règle de référence")).toBeInTheDocument();
  });
  it("dit « pas de prévision » avec le motif", () => {
    render(<InfoBulleMarche entite={entites[1]} libelleCereale="mil" etat="reference" />);
    expect(screen.getByText("pas de prévision")).toBeInTheDocument();
    expect(screen.getByText("Prix figés")).toBeInTheDocument();
    expect(screen.queryByText("règle de référence")).not.toBeInTheDocument();
  });
  it("sans ligne pour la céréale : pas de prévision", () => {
    render(<InfoBulleMarche entite={entites[2]} libelleCereale="mil" etat="modele" />);
    expect(screen.getByText("pas de prévision")).toBeInTheDocument();
  });
  it("propose la fiche du marché quand l'info-bulle est épinglée", () => {
    render(<InfoBulleMarche entite={entites[0]} libelleCereale="mil" etat="modele" href="/marches/1?reunion=2026-12" />);
    expect(screen.getByRole("link", { name: "Ouvrir la fiche du marché" })).toHaveAttribute("href", "/marches/1?reunion=2026-12");
  });
});

describe("ListeMarches", () => {
  it("liste tous les marchés, triés par région puis nom, avec un lien vers la fiche", () => {
    render(<ListeMarches entites={entites} libelleCereale="mil" reunion="2026-12" etat="modele" />);
    const table = screen.getByRole("table", { name: /Marchés suivis, mil/ });
    const liens = within(table).getAllByRole("link");
    expect(liens.map((l) => l.textContent)).toEqual(["Boromo", "Dori", "Kaya"]);
    expect(liens[2]).toHaveAttribute("href", "/marches/1?reunion=2026-12");
    expect(within(table).getAllByText("pas de prévision").length).toBeGreaterThanOrEqual(2);
  });
  it("signale la règle de référence dans la légende du tableau", () => {
    render(<ListeMarches entites={entites} libelleCereale="mil" reunion={null} etat="reference" />);
    expect(screen.getByText("règle de référence")).toBeInTheDocument();
  });
});
