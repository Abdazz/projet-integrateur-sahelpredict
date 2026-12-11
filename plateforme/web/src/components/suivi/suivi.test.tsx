import { render, screen, within } from "@testing-library/react";
import { describe, expect, test } from "vitest";
import type { components } from "@/lib/api/types";
import { ExplicationMois } from "./ExplicationMois";
import { TableauSuivi } from "./TableauSuivi";
import { Ventilation } from "./Ventilation";

type Mois = components["schemas"]["MoisSuiviSortie"];

const NBSP = " ";

function mois(partiel: Partial<Mois> = {}): Mois {
  return {
    mois_cible: "2026-11",
    publication_id: 7,
    mois_origine: "2026-08",
    publiee_le: "2026-11-02T08:30:00Z",
    prix_revises: 0,
    cas: 120,
    cas_bornes: 118,
    mae_modele: 20.5,
    mae_reference: 24.3,
    avantage: -3.8,
    couverture_pct: 81.4,
    alertes: { justes: 3, manquees: 5, fausses: 2 },
    ...partiel,
  };
}

describe("TableauSuivi", () => {
  test("une ligne par mois cible, avec les mesures en français", () => {
    render(<TableauSuivi mois={[mois()]} />);
    const ligne = screen.getByRole("row", { name: /novembre 2026/ });
    expect(ligne).toHaveTextContent("août 2026");
    expect(ligne.textContent).toContain("2 novembre 2026 à 8\u00a0h\u00a030");
    expect(ligne).toHaveTextContent("20,5");
    expect(ligne).toHaveTextContent("24,3");
    expect(ligne.textContent).toContain(`le modèle fait mieux de 3,8${NBSP}FCFA/kg`);
    expect(ligne.textContent).toContain(`81,4${NBSP}%`);
    expect(within(ligne).getByText("sur 118")).toBeInTheDocument();
  });

  test("« dont 1 prix révisé » au singulier quand prix_revises = 1", () => {
    render(<TableauSuivi mois={[mois({ prix_revises: 1 })]} />);
    expect(screen.getByText("dont 1 prix révisé")).toBeInTheDocument();
  });

  test("« dont 3 prix révisés » au pluriel, rien quand il n'y en a pas", () => {
    const { rerender } = render(<TableauSuivi mois={[mois({ prix_revises: 3 })]} />);
    expect(screen.getByText("dont 3 prix révisés")).toBeInTheDocument();
    rerender(<TableauSuivi mois={[mois({ prix_revises: 0 })]} />);
    expect(screen.queryByText(/prix révisé/)).toBeNull();
  });

  test("valeurs absentes : non mesuré, jamais zéro", () => {
    render(<TableauSuivi mois={[mois({ mae_modele: null, mae_reference: null, avantage: null, couverture_pct: null })]} />);
    const ligne = screen.getByRole("row", { name: /novembre 2026/ });
    expect(ligne).toHaveTextContent("non mesuré");
    expect(ligne).toHaveTextContent("non mesurée");
  });

  test("en-têtes des alertes : risques de hausse justes, manqués, fausses alertes", () => {
    render(<TableauSuivi mois={[mois()]} />);
    expect(screen.getByRole("columnheader", { name: "Risques de hausse justes" })).toBeInTheDocument();
    expect(screen.getByRole("columnheader", { name: "Risques de hausse manqués" })).toBeInTheDocument();
    expect(screen.getByRole("columnheader", { name: "Fausses alertes" })).toBeInTheDocument();
  });
});

describe("Ventilation", () => {
  const base = {
    cas: 40,
    cas_bornes: 40,
    mae_modele: 25,
    mae_reference: 22,
    avantage: 3,
    couverture_pct: 75,
    alertes: { justes: 1, manquees: 2, fausses: 3 },
  };

  test("région et céréale : libellés de l'API, tels quels", () => {
    render(
      <Ventilation
        regions={[{ ...base, region: "nord", region_libelle: "Nord" }]}
        cereales={[{ ...base, cereale: "mil", cereale_libelle: "Mil" }]}
      />,
    );
    expect(screen.getByRole("heading", { name: "Par région" })).toBeInTheDocument();
    expect(screen.getByRole("heading", { name: "Par céréale" })).toBeInTheDocument();
    expect(screen.getByRole("row", { name: /Nord/ }).textContent).toContain(`la référence fait mieux de 3,0${NBSP}FCFA/kg`);
    expect(screen.getByRole("row", { name: /Mil/ })).toBeInTheDocument();
  });
});

describe("ExplicationMois", () => {
  test("seuil de l'événement fourni par l'API, avec une espace insécable avant « % »", () => {
    const { container } = render(<ExplicationMois seuilPct={25} />);
    expect(container.textContent).toContain(`hausse réelle est un prix de plus de 25${NBSP}% au-dessus du dernier prix publié`);
    expect(container.textContent).not.toContain("20");
    expect(container.textContent).toContain(`sans signal${NBSP}; une fausse alerte`);
    expect(container.textContent).toContain(`en FCFA par kilogramme${NBSP}: plus elles sont basses`);
  });
});
