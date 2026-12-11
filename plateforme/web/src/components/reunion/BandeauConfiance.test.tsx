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
    seuil_alerte_pct: null,
    methode_intervalle: null,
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

  test("seuil d'alerte effectif et méthode de l'intervalle annoncés (mode référence compris)", () => {
    render(
      <BandeauConfiance
        etat={etat({
          etat: "reference",
          grandeur: "reference",
          seuil_alerte_pct: 3.5,
          methode_intervalle: "quantiles à 10\u00a0% et 90\u00a0% des erreurs de validation de la naïve corrigée, par céréale",
        })}
      />,
    );
    // textContent brut : toHaveTextContent normaliserait les espaces insécables.
    const texte = screen.getByRole("status").textContent ?? "";
    expect(texte).toContain("Risque de hausse\u00a0: hausse prévue de plus de 3,5\u00a0%");
    expect(texte).toContain("Intervalle à 80\u00a0%\u00a0: quantiles à 10\u00a0% et 90\u00a0% des erreurs de validation de la naïve corrigée");
  });

  test("aucune prévision affichée : pas de seuil annoncé", () => {
    render(<BandeauConfiance etat={etat({ etat: "donnees_trop_anciennes" })} />);
    expect(screen.getByRole("status")).not.toHaveTextContent("Risque de hausse");
  });
});
