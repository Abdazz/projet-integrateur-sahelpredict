import { act, render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, test, vi } from "vitest";
import type { components } from "@/lib/api/types";

type Ligne = components["schemas"]["LignePrevision"];

let requete = "";
vi.mock("next/navigation", () => ({ useSearchParams: () => new URLSearchParams(requete) }));
const PUT = vi.fn();
const DELETE = vi.fn();
vi.mock("@/lib/api/client", () => ({ apiClient: { PUT: (...a: unknown[]) => PUT(...a), DELETE: (...a: unknown[]) => DELETE(...a) } }));

import { TableauPrevisions } from "./TableauPrevisions";

function ligne(partiel: Partial<Ligne> & { market_id: number; marche: string }): Ligne {
  return {
    alerte: false,
    borne_basse: 90,
    borne_haute: 110,
    cereale: "mil",
    cereale_libelle: "mil",
    dernier_prix: 100,
    horizon: 3,
    libelle_reference: "naïve corrigée",
    mois_cible: "2026-12",
    mois_origine: "2026-09",
    motif_absence: null,
    prevision: 100,
    qualite: { figees_24m: 0, manquants_24m: 0, suspects_24m: 0 },
    reference: 99,
    region: "Nord",
    region_libelle: "Nord",
    selectionnee: false,
    variation_pct: 1,
    ...partiel,
  };
}

const LIGNES = [
  ligne({ market_id: 1, marche: "Kaya", region: "Centre-Nord", region_libelle: "Centre-Nord" }),
  ligne({ market_id: 2, marche: "Dori" }),
  ligne({ market_id: 3, marche: "Titao", qualite: { figees_24m: 3, manquants_24m: 0, suspects_24m: 1 } }),
];

function monter(etat = "modele", lignes = LIGNES) {
  return render(<TableauPrevisions lignes={lignes} etat={etat} moisReunion="2026-12" reunion={null} />);
}
const nbLignesTableau = () => within(screen.getAllByRole("table")[0]).getAllByRole("row").length - 1;
const caseDe = (nom: RegExp) => screen.getAllByRole("checkbox", { name: nom })[0];

beforeEach(() => {
  requete = "";
  PUT.mockReset();
  DELETE.mockReset();
  window.history.replaceState(null, "", "/marches");
});

describe("resynchronisation avec l'adresse", () => {
  test("une navigation vers /marches sans filtre réinitialise filtres et recherche", () => {
    requete = "reunion=2026-12&region=Centre-Nord&q=kaya";
    const { rerender } = monter();
    expect(nbLignesTableau()).toBe(1);
    expect((screen.getByLabelText("Rechercher un marché") as HTMLInputElement).value).toBe("kaya");

    requete = "reunion=2026-12";
    rerender(<TableauPrevisions lignes={LIGNES} etat="modele" moisReunion="2026-12" reunion={null} />);
    expect(nbLignesTableau()).toBe(3);
    expect((screen.getByLabelText("Rechercher un marché") as HTMLInputElement).value).toBe("");
  });

  test("l'adresse écrite par la liste elle-même ne réinitialise rien", async () => {
    const { rerender } = monter();
    await userEvent.type(screen.getByLabelText("Rechercher un marché"), "kaya");
    expect(window.location.search).toContain("q=kaya");
    requete = window.location.search.slice(1);
    rerender(<TableauPrevisions lignes={LIGNES} etat="modele" moisReunion="2026-12" reunion={null} />);
    expect(nbLignesTableau()).toBe(1);
    expect((screen.getByLabelText("Rechercher un marché") as HTMLInputElement).value).toBe("kaya");
  });
});

describe("résynchronisation : retard de useSearchParams", () => {
  test("une requête intermédiaire déjà écrite et revue tardivement ne réécrit pas la recherche", async () => {
    const { rerender } = monter();
    await userEvent.type(screen.getByLabelText("Rechercher un marché"), "ka");
    requete = "q=k"; // revue avec retard, alors que « ka » est déjà saisi
    rerender(<TableauPrevisions lignes={LIGNES} etat="modele" moisReunion="2026-12" reunion={null} />);
    expect((screen.getByLabelText("Rechercher un marché") as HTMLInputElement).value).toBe("ka");
    requete = "q=ka";
    rerender(<TableauPrevisions lignes={LIGNES} etat="modele" moisReunion="2026-12" reunion={null} />);
    requete = "reunion=2026-12"; // vraie navigation ensuite
    rerender(<TableauPrevisions lignes={LIGNES} etat="modele" moisReunion="2026-12" reunion={null} />);
    expect((screen.getByLabelText("Rechercher un marché") as HTMLInputElement).value).toBe("");
  });
});

describe("sélection", () => {
  test("bascule optimiste, puis confirmée par l'API", async () => {
    let fin!: (v: unknown) => void;
    PUT.mockReturnValue(new Promise((r) => (fin = r)));
    monter();
    const c = caseDe(/^Ajouter Kaya mil à ma sélection$/);
    await userEvent.click(c);
    expect(caseDe(/^Retirer Kaya mil de ma sélection$/)).toBeChecked();
    expect(caseDe(/^Retirer Kaya mil de ma sélection$/)).toHaveAttribute("aria-busy", "true");
    await act(async () => fin({ response: { ok: true } }));
    expect(caseDe(/^Retirer Kaya mil de ma sélection$/)).toHaveAttribute("aria-busy", "false");
    expect(PUT).toHaveBeenCalledWith(
      "/api/v1/selections/{mois_reunion}/{market_id}/{cereale}",
      expect.objectContaining({ params: { path: { mois_reunion: "2026-12", market_id: 1, cereale: "mil" } }, body: { note: "" } }),
    );
  });

  test("échec : retour arrière et message accessible", async () => {
    PUT.mockResolvedValue({ response: { ok: false } });
    monter();
    await userEvent.click(caseDe(/^Ajouter Dori mil à ma sélection$/));
    await waitFor(() => expect(screen.getByRole("alert")).toHaveTextContent(/Dori.*n'a pas pu être enregistrée/));
    expect(caseDe(/^Ajouter Dori mil à ma sélection$/)).not.toBeChecked();
  });

  test("exception réseau : même retour arrière", async () => {
    PUT.mockRejectedValue(new Error("réseau"));
    monter();
    await userEvent.click(caseDe(/^Ajouter Dori mil à ma sélection$/));
    await waitFor(() => expect(screen.getByRole("alert")).toBeInTheDocument());
    expect(caseDe(/^Ajouter Dori mil à ma sélection$/)).not.toBeChecked();
  });

  test("double clic pendant l'envoi : un seul appel", async () => {
    let fin!: (v: unknown) => void;
    PUT.mockReturnValue(new Promise((r) => (fin = r)));
    monter();
    const c = caseDe(/^Ajouter Kaya mil à ma sélection$/);
    await userEvent.dblClick(c);
    expect(PUT).toHaveBeenCalledTimes(1);
    expect(DELETE).not.toHaveBeenCalled();
    await act(async () => fin({ response: { ok: true } }));
  });

  test("pendant l'envoi, la case est visiblement en attente", async () => {
    let fin!: (v: unknown) => void;
    PUT.mockReturnValue(new Promise((r) => (fin = r)));
    monter();
    await userEvent.click(caseDe(/^Ajouter Kaya mil à ma sélection$/));
    expect(caseDe(/^Retirer Kaya mil/).className).toMatch(/opacity-50/);
    await act(async () => fin({ response: { ok: true } }));
    expect(caseDe(/^Retirer Kaya mil/).className).not.toMatch(/opacity-50/);
  });

  test("une ligne déjà sélectionnée se retire par DELETE", async () => {
    DELETE.mockResolvedValue({ response: { ok: true } });
    monter("modele", [ligne({ market_id: 1, marche: "Kaya", selectionnee: true })]);
    await userEvent.click(caseDe(/^Retirer Kaya mil de ma sélection$/));
    await waitFor(() => expect(DELETE).toHaveBeenCalledTimes(1));
    expect(caseDe(/^Ajouter Kaya mil à ma sélection$/)).not.toBeChecked();
  });
});

describe("qualité et mode référence", () => {
  test("info-bulle : ouverte au focus, fermée par Échap", async () => {
    monter();
    const bouton = screen.getAllByRole("button", { name: /Qualité des données/ })[0];
    const bulle = screen.getAllByRole("tooltip")[0];
    expect(bulle).toHaveTextContent("3 valeurs figées et 1 variation suspecte sur 24 mois");
    expect(bulle).toHaveAttribute("data-ouverte", "false");
    act(() => bouton.focus());
    expect(bulle).toHaveAttribute("data-ouverte", "true");
    await userEvent.keyboard("{Escape}");
    expect(bulle).toHaveAttribute("data-ouverte", "false");
  });

  test("sans anomalie : « aucune anomalie » pour les lecteurs d'écran, pas de pictogramme", () => {
    monter("modele", [LIGNES[1]]);
    expect(screen.getAllByText("aucune anomalie").length).toBeGreaterThan(0);
    expect(screen.getAllByText("aucune anomalie")[0]).toHaveClass("sr-only");
    expect(screen.queryByRole("button", { name: /Qualité des données/ })).toBeNull();
  });

  test("mode référence : étiquette « règle de référence » sur chaque prévision", () => {
    monter("reference");
    expect(screen.getAllByText("règle de référence").length).toBeGreaterThanOrEqual(3);
  });

  test("mode modèle : pas d'étiquette", () => {
    monter("modele");
    expect(screen.queryByText("règle de référence")).toBeNull();
  });
});

describe("sansSelection (aperçu d'un brouillon)", () => {
  test("par défaut : cases « Ma sélection » et export présents", () => {
    monter();
    expect(screen.getAllByRole("checkbox", { name: /ma sélection/ }).length).toBeGreaterThan(0);
    const groupe = screen.getByRole("group", { name: "Exporter" });
    expect(within(groupe).getAllByRole("link").map((l) => [l.getAttribute("aria-label"), l.getAttribute("href")])).toEqual([
      ["Exporter la liste au format Excel", "/api/v1/exports/2026-12/liste.xlsx"],
      ["Exporter la liste au format CSV", "/api/v1/exports/2026-12/liste.csv"],
      ["Exporter la liste au format PDF", "/api/v1/exports/2026-12/liste.pdf"],
    ]);
  });

  test("sansSelection : ni case, ni colonne « Ma sélection », ni export ; le reste inchangé", () => {
    render(<TableauPrevisions lignes={LIGNES} etat="modele" moisReunion="2026-12" reunion={null} sansSelection />);
    expect(screen.queryAllByRole("checkbox", { name: /ma sélection/ })).toHaveLength(0);
    expect(screen.queryByText("Ma sélection")).toBeNull();
    expect(screen.queryByRole("link", { name: /Exporter/ })).toBeNull();
    expect(screen.queryByRole("group", { name: "Exporter" })).toBeNull();
    expect(nbLignesTableau()).toBe(3);
    expect(screen.getByRole("columnheader", { name: /Autre méthode/ })).toBeInTheDocument();
    expect(screen.getByRole("columnheader", { name: /Intervalle à 80/ })).toBeInTheDocument();
  });
});

describe("marchés suivis", () => {
  function monterSuivis(suivis: number[] | null) {
    return render(
      <TableauPrevisions lignes={LIGNES} etat="modele" moisReunion="2026-12" reunion={null} suivis={suivis} />,
    );
  }

  test("suivis=1 : seules les lignes des marchés suivis ; case cochée", () => {
    requete = "suivis=1";
    monterSuivis([2, 3]);
    expect(nbLignesTableau()).toBe(2);
    expect(within(screen.getAllByRole("table")[0]).queryByText("Kaya")).not.toBeInTheDocument();
    expect(screen.getByRole("checkbox", { name: "Seulement mes marchés suivis" })).toBeChecked();
  });

  test("la case écrit suivis=1 dans l'adresse puis le retire", async () => {
    monterSuivis([2]);
    const caseSuivis = screen.getByRole("checkbox", { name: "Seulement mes marchés suivis" });
    await userEvent.click(caseSuivis);
    expect(window.location.search).toContain("suivis=1");
    expect(nbLignesTableau()).toBe(1);
    await userEvent.click(caseSuivis);
    expect(window.location.search).not.toContain("suivis");
    expect(nbLignesTableau()).toBe(3);
  });

  test("un marché suivi porte une étoile décorative et le texte masqué « (suivi) »", () => {
    monterSuivis([2]);
    const ligneDori = within(screen.getAllByRole("table")[0]).getByRole("rowheader", { name: "Dori (suivi)" });
    expect(ligneDori.querySelector("svg")).toHaveAttribute("aria-hidden", "true");
    expect(within(screen.getAllByRole("table")[0]).getByRole("rowheader", { name: "Kaya" })).toBeInTheDocument();
  });

  test("aucun marché suivi et filtre actif : invitation à suivre des marchés depuis leur fiche", () => {
    requete = "suivis=1";
    monterSuivis([]);
    expect(screen.getByText(/Vous ne suivez aucun marché/)).toBeInTheDocument();
  });

  test("marchés suivis indisponibles : ni case ni étoile, filtre ignoré et signalé", () => {
    requete = "suivis=1";
    monterSuivis(null);
    expect(screen.queryByRole("checkbox", { name: "Seulement mes marchés suivis" })).not.toBeInTheDocument();
    expect(nbLignesTableau()).toBe(3);
    expect(screen.getByText(/marchés suivis n'ont pas pu être chargés/)).toBeInTheDocument();
  });

  test("sans la prop (aperçu de l'administration) : ni case ni message", () => {
    monter();
    expect(screen.queryByRole("checkbox", { name: "Seulement mes marchés suivis" })).not.toBeInTheDocument();
    expect(screen.queryByText(/marchés suivis/)).not.toBeInTheDocument();
  });
});

describe("lien vers la fiche du marché", () => {
  test("le nom du marché mène à sa fiche (tableau et carte mobile), réunion conservée", () => {
    render(<TableauPrevisions lignes={LIGNES} etat="modele" moisReunion="2026-11" reunion="2026-11" suivis={[2]} />);
    const tableau = screen.getAllByRole("table")[0];
    expect(within(tableau).getByRole("link", { name: "Kaya" })).toHaveAttribute("href", "/marches/1?reunion=2026-11");
    // L'étoile reste hors du lien ; l'en-tête de ligne garde « (suivi) ».
    expect(within(tableau).getByRole("link", { name: "Dori" })).toHaveAttribute("href", "/marches/2?reunion=2026-11");
    expect(within(tableau).getByRole("rowheader", { name: "Dori (suivi)" })).toBeInTheDocument();
    const cartes = screen.getByRole("list", { name: "Prévisions par marché et par céréale" });
    expect(within(cartes).getByRole("link", { name: "Titao" })).toHaveAttribute("href", "/marches/3?reunion=2026-11");
  });

  test("réunion par défaut : lien sans ?reunion= ; la case « Ma sélection » est inchangée", async () => {
    PUT.mockResolvedValue({ response: { ok: true, status: 200 } });
    monter();
    expect(within(screen.getAllByRole("table")[0]).getByRole("link", { name: "Kaya" })).toHaveAttribute("href", "/marches/1");
    await userEvent.click(caseDe(/Kaya/));
    expect(PUT).toHaveBeenCalledTimes(1);
  });

  test("aperçu d'un brouillon (sansSelection) : pas de lien, la fiche montrerait la réunion publiée", () => {
    render(<TableauPrevisions lignes={LIGNES} etat="modele" moisReunion="2026-12" reunion={null} sansSelection />);
    expect(screen.queryByRole("link", { name: "Kaya" })).not.toBeInTheDocument();
  });
});
