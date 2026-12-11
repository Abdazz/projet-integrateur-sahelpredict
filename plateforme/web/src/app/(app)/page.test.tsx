import { render, screen } from "@testing-library/react";
import { beforeEach, describe, expect, test, vi } from "vitest";

const chargerReunion = vi.fn();
vi.mock("@/lib/reunion-serveur", () => ({ chargerReunion: (...a: unknown[]) => chargerReunion(...a) }));
vi.mock("@/lib/api/serveur", () => ({ siIndisponible: () => null }));

import Accueil from "./page";

function reunion(partiel: Record<string, unknown>) {
  return {
    statut: "ok",
    demande: null,
    api: { GET: vi.fn() },
    data: {
      mois_reunion: "2027-03",
      mois_cible: "2027-04",
      horizon: 5,
      dernier_mois_publie: "2026-10",
      mois_origine: null,
      chiffres: {},
      lignes: [],
      etat: {
        etat: "donnees_trop_anciennes",
        grandeur: "aucune",
        message: "Les données publiées datent de trop longtemps pour afficher une prévision.",
        sous_surveillance: false,
        erreur_modele_3m: null,
        erreur_reference_3m: null,
        mois_de_suivi: 0,
        seuil_alerte_pct: null,
        methode_intervalle: null,
      },
      ...partiel,
    },
  };
}

beforeEach(() => chargerReunion.mockReset());

describe("accueil, données trop anciennes", () => {
  test("sous-titre sans horizon, message sans « pas encore été publiés »", async () => {
    chargerReunion.mockResolvedValue(reunion({}));
    const { container } = render(await Accueil({ searchParams: Promise.resolve({}) }));
    expect(container.textContent).not.toMatch(/horizon/i);
    expect(container.textContent).toContain("Derniers prix publiés\u00a0: octobre 2026");
    expect(screen.getByText(/datent de trop longtemps pour cette réunion/)).toBeInTheDocument();
    expect(container.textContent).not.toMatch(/pas encore été publiés/);
  });

  test("aucun prix publié", async () => {
    chargerReunion.mockResolvedValue(reunion({ dernier_mois_publie: null }));
    const { container } = render(await Accueil({ searchParams: Promise.resolve({}) }));
    expect(container).toHaveTextContent("Aucun prix publié");
    expect(container.textContent).not.toMatch(/horizon/i);
  });
});
