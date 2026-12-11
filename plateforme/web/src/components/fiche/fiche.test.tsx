import { render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, test, vi } from "vitest";
import type { components } from "@/lib/api/types";

type Ligne = components["schemas"]["LignePrevision"];

const PUT = vi.fn();
const DELETE = vi.fn();
vi.mock("@/lib/api/client", () => ({ apiClient: { PUT: (...a: unknown[]) => PUT(...a), DELETE: (...a: unknown[]) => DELETE(...a) } }));
// Le graphique (SVG mesuré) est testé à part : ici seule la fiche l'est.
vi.mock("./GraphiqueSerie", () => ({ GraphiqueSerie: ({ cereale }: { cereale: string }) => <div data-testid="graphique">{cereale}</div> }));

import { formatPct } from "@/lib/format";
import { ContenuFiche } from "./ContenuFiche";
import { PrevisionsPassees } from "./PrevisionsPassees";
import { QualiteDonnees } from "./QualiteDonnees";
import { Voisins } from "./Voisins";

function ligne(p: Partial<Ligne> = {}): Ligne {
  return {
    alerte: false,
    borne_basse: 250,
    borne_haute: 320,
    cereale: "mil",
    cereale_libelle: "mil",
    dernier_prix: 299,
    horizon: 3,
    libelle_reference: "naïve corrigée",
    marche: "Boromo",
    market_id: 7,
    mois_cible: "2027-01",
    mois_origine: "2026-10",
    motif_absence: null,
    prevision: 279,
    qualite: { figees_24m: 0, manquants_24m: 0, suspects_24m: 0 },
    reference: 271,
    region: "Boucle Du Mouhoun",
    region_libelle: "Boucle du Mouhoun",
    selectionnee: false,
    variation_pct: -6.7,
    ...p,
  };
}
const cereales = [
  { code: "mil", libelle: "mil", points: [], passees: [] },
  { code: "sorgho", libelle: "sorgho", points: [], passees: [] },
];
const lignes = [ligne(), ligne({ cereale: "sorgho", cereale_libelle: "sorgho" })];

beforeEach(() => {
  PUT.mockReset().mockResolvedValue({ response: { ok: true } });
  DELETE.mockReset().mockResolvedValue({ response: { ok: true } });
});

describe("ContenuFiche", () => {
  const monter = (l = lignes, apercus: Ligne[] = []) =>
    render(<ContenuFiche marche="Boromo" lignes={l} apercus={apercus} cereales={cereales} moisReunion="2026-12" reference={false} message="Pas de prévision." />);

  test("ajoute puis retire une céréale de la sélection, avec le bon appel", async () => {
    const u = userEvent.setup();
    monter();
    await u.click(screen.getAllByRole("button", { name: /Ajouter à ma sélection/ })[1]);
    await waitFor(() => expect(PUT).toHaveBeenCalled());
    expect(PUT.mock.calls[0][1].params.path).toEqual({ mois_reunion: "2026-12", market_id: 7, cereale: "sorgho" });
    const retirer = await screen.findByRole("button", { name: /Retirer de ma sélection/ });
    await u.click(retirer);
    await waitFor(() => expect(DELETE).toHaveBeenCalled());
    await waitFor(() => expect(screen.queryByRole("button", { name: /Retirer de ma sélection/ })).toBeNull());
  });

  test("revient en arrière et l'annonce si l'API refuse", async () => {
    PUT.mockResolvedValue({ response: { ok: false } });
    const u = userEvent.setup();
    monter();
    await u.click(screen.getAllByRole("button", { name: /Ajouter à ma sélection/ })[0]);
    expect(await screen.findByRole("alert")).toHaveTextContent("n'a pas pu être enregistrée");
    expect(screen.queryByRole("button", { name: /Retirer de ma sélection/ })).toBeNull();
  });

  test("le graphique suit la céréale choisie", async () => {
    const u = userEvent.setup();
    monter();
    expect(screen.getByTestId("graphique")).toHaveTextContent("mil");
    await u.click(within(screen.getByRole("group", { name: "Céréale du graphique" })).getByRole("button", { name: "sorgho" }));
    expect(screen.getByTestId("graphique")).toHaveTextContent("sorgho");
  });

  test("aperçu du mois suivant : seulement s'il existe, avec son horizon", () => {
    monter(lignes, [ligne({ horizon: 4, mois_cible: "2027-02", prevision: 287 })]);
    expect(screen.getAllByText("Aperçu du mois suivant")).toHaveLength(1);
    expect(screen.getByText(/Prévision à 4 mois pour février 2027/)).toBeInTheDocument();
  });

  test("séries ou prévisions passées en échec : « Données indisponibles », jamais « aucune prévision »", () => {
    render(
      <ContenuFiche
        marche="Boromo"
        lignes={lignes}
        apercus={[]}
        cereales={[{ code: "mil", libelle: "mil", points: null, passees: null }]}
        moisReunion="2026-12"
        reference={false}
        message={null}
      />,
    );
    expect(screen.queryByTestId("graphique")).toBeNull();
    expect(screen.getAllByText("Données indisponibles pour le moment.")).toHaveLength(2);
    expect(screen.queryByText(/Aucune prévision archivée/)).toBeNull();
  });

  test("typographie : espace insécable avant « % » et « : » dans les cartes", () => {
    monter(lignes, [ligne({ horizon: 4, mois_cible: "2027-02", prevision: 287 })]);
    const t = document.body.textContent ?? "";
    expect(t).toContain("Intervalle à 80\u00a0%");
    expect(t).toContain("février 2027\u00a0: plus incertaine");
    expect(t).not.toMatch(/80 %/);
  });

  test("sans ligne : le message, pas de carte", () => {
    monter([]);
    expect(screen.getByText("Pas de prévision.")).toBeInTheDocument();
    expect(screen.queryByText("Aperçu du mois suivant")).toBeNull();
  });
});

describe("PrevisionsPassees", () => {
  test("appel en échec : « Données indisponibles », pas le message de liste vide", () => {
    render(<PrevisionsPassees passees={null} cereale="mil" />);
    expect(screen.getByText("Données indisponibles pour le moment.")).toBeInTheDocument();
    expect(screen.queryByText(/Aucune prévision archivée/)).toBeNull();
  });
  test("message vide verbatim", () => {
    render(<PrevisionsPassees passees={[]} cereale="mil" />);
    expect(screen.getByText("Aucune prévision archivée n'a encore été comparée à un prix publié.")).toBeInTheDocument();
  });
  test("erreur signée en FCFA/kg et en %, la plus récente d'abord", () => {
    render(
      <PrevisionsPassees
        cereale="mil"
        passees={[
          { mois_cible: "2026-08", prevision: 250, realise: 200, erreur: 50, publiee_le: "2026-05-10T08:00:00Z" },
          { mois_cible: "2026-09", prevision: 190, realise: 200, erreur: -10, publiee_le: "2026-06-10T08:00:00Z" },
        ]}
      />,
    );
    const lignes = within(screen.getAllByRole("table")[0]).getAllByRole("row");
    expect(lignes[1]).toHaveTextContent("septembre 2026");
    expect(lignes[1]).toHaveTextContent("-10");
    expect(lignes[1].textContent).toContain(formatPct(-5));
    expect(lignes[2]).toHaveTextContent("+50");
    expect(lignes[2].textContent).toContain(formatPct(25));
    expect(lignes[2]).toHaveTextContent("10 mai 2026");
  });
});

describe("Voisins", () => {
  test("liens vers la fiche voisine en conservant la réunion", () => {
    render(
      <Voisins
        reunion="2026-12"
        voisins={[{ market_id: 9, nom: "Fara", region: "x", region_libelle: "Boucle du Mouhoun", latitude: 0, longitude: 0, distance_km: 30.4, lignes: [ligne({ market_id: 9 })] }]}
      />,
    );
    expect(screen.getByRole("link", { name: "Fara" })).toHaveAttribute("href", "/marches/9?reunion=2026-12");
    expect(screen.getByText(/à 30 km/)).toBeInTheDocument();
  });
});

describe("QualiteDonnees", () => {
  test("libellé de céréale de l'API (maïs)", () => {
    render(<QualiteDonnees qualite={{ mais: { figees_24m: 0, suspects_24m: 0, manquants_24m: 0 } }} libelles={{ mais: "maïs" }} />);
    expect(screen.getByRole("row", { name: /maïs/ })).toBeInTheDocument();
  });
  test("compte figées, suspectes et manquantes, et explique les mots", () => {
    render(<QualiteDonnees qualite={{ mil: { figees_24m: 5, suspects_24m: 2, manquants_24m: 1 } }} libelles={{ mil: "mil" }} />);
    expect(screen.getByRole("row", { name: /mil 5 2 1/ })).toBeInTheDocument();
    expect(screen.getByText(/même prix répété pendant 4 mois ou plus/)).toBeInTheDocument();
  });
});
