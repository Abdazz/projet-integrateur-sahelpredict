import { render, screen } from "@testing-library/react";
import { readFileSync } from "node:fs";
import { describe, expect, test } from "vitest";
import { ContenuMethode } from "./ContenuMethode";

const contenu = JSON.parse(readFileSync("../api/sahelapi/contenu/methode.json", "utf8"));

const complet = {
  ...contenu,
  modele: { nom: "M", version: "1.0", date_entrainement: "2026-12-03", description: "moyenne de deux prévisions" },
  performances: {
    validation: { protocole: "7 plis annuels", mae_h3: 23.68, reference_h3: 24.09, plis_gagnes_h3: 6, mae_h4: 27.57, reference_h4: 28.1, plis_gagnes_h4: 6 },
    test: {
      statut: "seconde utilisation",
      mae_h3: 21.67, ic95_mae_h3: [17.8, 26.88], naive_corrigee_h3: 22.91, naive_h3: 24.43,
      gain_sur_naive_corrigee_h3: { valeur: 1.24, ic95: [0.42, 2.13] },
      mae_h4: 26.75, naive_corrigee_h4: 28.19, couverture_intervalle_80_h3: 0.817, largeur_intervalle_80_h3: 79.3,
      alertes_h3: { rappel: 0.455, precision: 0.098, alertes: 205, evenements: 44, vrais_positifs: 20 },
    },
  },
  alerte: { definition: "d", evenement_vise: "hausse réelle de plus de 20 % à l'horizon h", seuils: { h3: 0.055, h4: 0.065 } },
  donnees: { source: "PAM", periode: ["2015-01", "2026-10"], marches: 40, regions: ["Nord"] },
};

describe("ContenuMethode", () => {
  test("une charge partielle (sans performances) affiche les sections sans planter", () => {
    render(<ContenuMethode methode={{ titre: "Méthode", sections: contenu.sections }} />);
    expect(screen.getByRole("heading", { level: 1, name: "Méthode" })).toBeInTheDocument();
    expect(screen.getAllByRole("heading", { level: 2 }).length).toBeGreaterThanOrEqual(contenu.sections.length);
    expect(screen.getByText("Chiffres indisponibles pour le moment.")).toBeInTheDocument();
    expect(screen.queryByRole("table")).toBeNull();
  });

  test("une charge vide ne plante pas", () => {
    render(<ContenuMethode methode={{}} />);
    expect(screen.getByText("Chiffres indisponibles pour le moment.")).toBeInTheDocument();
  });

  test("la charge complète affiche les tableaux", () => {
    render(<ContenuMethode methode={complet} />);
    expect(screen.getAllByRole("table")).toHaveLength(3);
    expect(screen.queryByText("Chiffres indisponibles pour le moment.")).toBeNull();
    expect(screen.getByText(/de plus de 20\s% repérées/)).toBeInTheDocument();
    expect(screen.getByText(/\(sur 7\)/)).toBeInTheDocument();
  });

  test("sans événement visé ni protocole, les valeurs codées en dur disparaissent", () => {
    const m = structuredClone(complet);
    m.alerte.evenement_vise = "";
    m.performances.validation.protocole = "validation chronologique";
    render(<ContenuMethode methode={m} />);
    expect(screen.queryByText(/20\s%\s*repérées/)).toBeNull();
    expect(screen.queryByText(/\(sur 7\)/)).toBeNull();
  });

  test("l'ancre « fiabilite » existe avec le contenu actuel de methode.json", () => {
    const { container } = render(<ContenuMethode methode={{ titre: "Méthode", sections: contenu.sections }} />);
    const cible = container.querySelector("#fiabilite");
    expect(cible).not.toBeNull();
    expect(cible?.querySelector("h2")?.textContent).toMatch(/confiance/i);
  });

  test("l'ancre « lot-final » (lien de la page de suivi) existe avec le contenu actuel de methode.json", () => {
    const { container } = render(<ContenuMethode methode={{ titre: "Méthode", sections: contenu.sections }} />);
    const cible = container.querySelector("#lot-final");
    expect(cible).not.toBeNull();
    expect(cible?.querySelector("h2")?.textContent).toMatch(/lot final/i);
  });
});
