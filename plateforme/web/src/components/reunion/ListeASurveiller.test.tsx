import { render, screen } from "@testing-library/react";
import { describe, expect, test } from "vitest";
import type { components } from "@/lib/api/types";
import { ListeASurveiller } from "./ListeASurveiller";

type Ligne = components["schemas"]["LignePrevision"];

function ligne(partiel: Partial<Ligne>): Ligne {
  return {
    market_id: 1,
    marche: "Dano",
    region: "Sud-Ouest",
    cereale: "mil",
    mois_origine: "2026-10",
    mois_cible: "2027-01",
    horizon: 3,
    dernier_prix: 200,
    prevision: 219,
    borne_basse: 183,
    borne_haute: 265,
    variation_pct: 9.5,
    alerte: false,
    reference: 199,
    libelle_reference: "naïve corrigée",
    motif_absence: null,
    qualite: { figees_24m: 0, manquants_24m: 0, suspects_24m: 0 },
    selectionnee: false,
    cereale_libelle: "mil",
    region_libelle: "Sud-Ouest",
    ...partiel,
  };
}

describe("ListeASurveiller", () => {
  test("mode modèle : l'autre méthode est la référence, pas d'étiquette de règle", () => {
    render(<ListeASurveiller lignes={[ligne({})]} alertes={0} hrefTout="/marches" etat="modele" />);
    expect(screen.getByText(/autre méthode \(naïve corrigée\)\s*: 199/)).toBeInTheDocument();
    expect(screen.queryByText("règle de référence")).not.toBeInTheDocument();
  });

  test("mode référence : prévision = naïve corrigée, référence = modèle ; étiquette neutre", () => {
    render(
      <ListeASurveiller
        lignes={[ligne({ prevision: 199, reference: 219, libelle_reference: "modèle" })]}
        alertes={0}
        hrefTout="/marches"
        etat="reference"
      />,
    );
    expect(screen.getByText("règle de référence")).toBeInTheDocument();
    expect(screen.getByText(/autre méthode \(modèle\)\s*: 219/)).toBeInTheDocument();
    expect(screen.queryByText(/référence \(modèle\)/)).not.toBeInTheDocument();
    expect(screen.getByRole("listitem").textContent?.replace(/\u00a0/g, " ")).toMatchInlineSnapshot(`"▲+9,5 %hausse prévue de 9,5 %Dano · milrègle de référenceSud-Ouest · Prévu 199 FCFA/kg (intervalle à 80 % : 183 à 265), autre méthode (modèle) : 219"`);
  });

  test("l'introduction suit les lignes affichées", () => {
    render(
      <ListeASurveiller
        lignes={[ligne({ variation_pct: -3 })]}
        alertes={0}
        hrefTout="/marches"
        etat="modele"
      />,
    );
    expect(screen.getByText(/aucune hausse notable/)).toBeInTheDocument();
  });
});
