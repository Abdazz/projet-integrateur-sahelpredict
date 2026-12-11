import { render, screen } from "@testing-library/react";
import { beforeEach, describe, expect, test, vi } from "vitest";

const chargerReunion = vi.fn();
vi.mock("@/lib/reunion-serveur", () => ({ chargerReunion: (...a: unknown[]) => chargerReunion(...a) }));
vi.mock("@/lib/api/serveur", () => ({ siIndisponible: () => null }));
const chargerFavoris = vi.fn();
vi.mock("@/lib/favoris-serveur", () => ({ chargerFavoris: () => chargerFavoris() }));
const chargerMoi = vi.fn();
vi.mock("@/lib/moi-serveur", () => ({ chargerMoi: () => chargerMoi() }));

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

beforeEach(() => {
  for (const f of [chargerReunion, chargerFavoris, chargerMoi]) f.mockReset();
  chargerFavoris.mockResolvedValue([{ market_id: 1, marche: "Kaya", region: "Centre-Nord", region_libelle: "Centre-Nord", cree_le: "2026-12-01T10:00:00Z" }]);
  chargerMoi.mockResolvedValue({ notifications_publication: false });
});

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

describe("accueil, carte « Vos marchés suivis »", () => {
  const publiee = () =>
    reunion({
      mois_origine: "2027-01",
      horizon: 3,
      chiffres: { alertes: 0, marches_suivis: 40, variation_moyenne_pct: { mil: null, sorgho: null, mais: null } },
      etat: { ...reunion({}).data.etat, etat: "modele", grandeur: "modele", message: "Prévisions du modèle." },
    });

  test("réunion publiée : carte présente, lien vers la liste filtrée et vers /compte#notifications", async () => {
    const r = publiee();
    r.api.GET.mockResolvedValue({ data: [] });
    chargerReunion.mockResolvedValue({ ...r, demande: "2027-03" });
    render(await Accueil({ searchParams: Promise.resolve({ reunion: "2027-03" }) }));
    expect(screen.getByRole("heading", { name: "Vos marchés suivis" })).toBeInTheDocument();
    expect(screen.getByRole("link", { name: /Voir vos marchés suivis/ })).toHaveAttribute(
      "href",
      "/marches?suivis=1&reunion=2027-03",
    );
    expect(screen.getByRole("link", { name: "Recevoir un courriel à chaque publication" })).toBeInTheDocument();
  });

  test("compte non lu (GET /moi en échec) : carte sans invitation au courriel", async () => {
    const r = publiee();
    r.api.GET.mockResolvedValue({ data: [] });
    chargerReunion.mockResolvedValue(r);
    chargerMoi.mockResolvedValue(null);
    render(await Accueil({ searchParams: Promise.resolve({}) }));
    expect(screen.getByRole("heading", { name: "Vos marchés suivis" })).toBeInTheDocument();
    expect(screen.queryByRole("link", { name: "Recevoir un courriel à chaque publication" })).not.toBeInTheDocument();
  });

  test("marchés suivis indisponibles : pas de carte", async () => {
    const r = publiee();
    r.api.GET.mockResolvedValue({ data: [] });
    chargerReunion.mockResolvedValue(r);
    chargerFavoris.mockResolvedValue(null);
    render(await Accueil({ searchParams: Promise.resolve({}) }));
    expect(screen.queryByRole("heading", { name: "Vos marchés suivis" })).not.toBeInTheDocument();
  });

  test("données trop anciennes : pas de carte, marchés suivis non demandés", async () => {
    chargerReunion.mockResolvedValue(reunion({}));
    render(await Accueil({ searchParams: Promise.resolve({}) }));
    expect(screen.queryByRole("heading", { name: "Vos marchés suivis" })).not.toBeInTheDocument();
    expect(chargerFavoris).not.toHaveBeenCalled();
  });
});
