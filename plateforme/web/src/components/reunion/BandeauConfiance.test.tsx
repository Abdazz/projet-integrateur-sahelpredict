import { render, screen } from "@testing-library/react";
import { describe, expect, test } from "vitest";
import type { components } from "@/lib/api/types";
import { BandeauConfiance } from "./BandeauConfiance";

type Etat = components["schemas"]["EtatSortie"];

function etat(partiel: Partial<Etat>): Etat {
  return {
    etat: "modele",
    grandeur: "modele",
    message: "Prévisions du modèle SahelPredict.",
    sous_surveillance: false,
    erreur_modele_3m: null,
    erreur_reference_3m: null,
    mois_de_suivi: 0,
    ...partiel,
  };
}

describe("BandeauConfiance", () => {
  test("affiche le message reçu de l'API, tel quel, dans une région d'état", () => {
    render(<BandeauConfiance etat={etat({ message: "Message de l'API, inchangé." })} />);
    const bandeau = screen.getByRole("status");
    expect(bandeau).toHaveTextContent("Message de l'API, inchangé.");
  });

  test("renvoie vers la page Méthode", () => {
    render(<BandeauConfiance etat={etat({})} />);
    expect(screen.getByRole("link", { name: "Comprendre la fiabilité" })).toHaveAttribute(
      "href",
      "/methode#fiabilite",
    );
  });

  test("erreur mesurée : l'horizon est annoncé", () => {
    render(<BandeauConfiance etat={etat({ erreur_modele_3m: 20.5, erreur_reference_3m: 19.9 })} />);
    expect(screen.getByRole("status")).toHaveTextContent("Erreur mesurée à un horizon de 3 mois.");
  });

  test("suivi insuffisant sans erreur mesurée : formulation au futur", () => {
    render(<BandeauConfiance etat={etat({ etat: "suivi_insuffisant" })} />);
    const bandeau = screen.getByRole("status");
    expect(bandeau).toHaveTextContent("La fiabilité sera mesurée à un horizon de 3 mois.");
    expect(bandeau).not.toHaveTextContent("Erreur mesurée");
  });

  test("un état par couleur : data-etat reprend l'état de l'API", () => {
    const { rerender } = render(<BandeauConfiance etat={etat({ etat: "reference" })} />);
    expect(screen.getByRole("status")).toHaveAttribute("data-etat", "reference");
    rerender(<BandeauConfiance etat={etat({ etat: "donnees_trop_anciennes" })} />);
    expect(screen.getByRole("status")).toHaveAttribute("data-etat", "donnees_trop_anciennes");
  });

  test("données trop anciennes : pas de mention d'erreur mesurée", () => {
    render(<BandeauConfiance etat={etat({ etat: "donnees_trop_anciennes" })} />);
    expect(screen.getByRole("status")).not.toHaveTextContent("horizon de 3 mois");
  });
});
