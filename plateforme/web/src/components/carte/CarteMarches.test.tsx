import { act, fireEvent, render, screen } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import type { components } from "@/lib/api/types";
import { entitesMarches } from "@/lib/carte";

type Ligne = components["schemas"]["LignePrevision"];

// MapLibre est remplacé par une carte factice qui garde ses gestionnaires : on les appelle comme le ferait la carte.
type Gestionnaire = (e: unknown) => void;
const etat = vi.hoisted(() => ({
  cartes: [] as unknown[],
  echecConstructeur: false,
  features: [] as { properties: { id: number } }[],
}));
const push = vi.hoisted(() => vi.fn());

vi.mock("maplibre-gl", () => {
  class Map {
    gestionnaires: Record<string, Gestionnaire[]> = {};
    sources = { marches: { setData: vi.fn() } };
    canevas = document.createElement("canvas");
    remove = vi.fn();
    resize = vi.fn();
    fitBounds = vi.fn();
    setMinZoom = vi.fn();
    setFilter = vi.fn();
    setPaintProperty = vi.fn();
    constructor() {
      if (etat.echecConstructeur) throw new Error("WebGL indisponible");
      etat.cartes.push(this);
    }
    on(type: string, f: Gestionnaire) {
      (this.gestionnaires[type] ??= []).push(f);
    }
    emettre(type: string, e: unknown = {}) {
      act(() => (this.gestionnaires[type] ?? []).forEach((f) => f(e)));
    }
    getCanvas() {
      return this.canevas;
    }
    getSource(nom: string) {
      return this.sources[nom as "marches"];
    }
    queryRenderedFeatures() {
      return etat.features;
    }
    setMissingStyleImageResolver() {}
    getZoom() {
      return 5;
    }
    setMaxZoom() {}
    hasImage() {
      return true;
    }
    addImage() {}
    easeTo() {}
  }
  return { Map, setWorkerUrl: vi.fn() };
});
vi.mock("next/navigation", () => ({ useRouter: () => ({ push }) }));

import CarteMarches from "./CarteMarches";

type CarteFausse = {
  emettre: (type: string, e?: unknown) => void;
  remove: ReturnType<typeof vi.fn>;
  resize: ReturnType<typeof vi.fn>;
  fitBounds: ReturnType<typeof vi.fn>;
  setMinZoom: ReturnType<typeof vi.fn>;
  sources: { marches: { setData: ReturnType<typeof vi.fn> } };
};
const carte = () => etat.cartes[0] as CarteFausse;

const ligne = (id: number): Ligne =>
  ({
    market_id: id, marche: "Kaya", region: "Centre-Nord", region_libelle: "Centre-Nord", cereale: "mil",
    cereale_libelle: "mil", variation_pct: 12, alerte: true, prevision: 260, dernier_prix: 240,
    borne_basse: 200, borne_haute: 330, reference: 250, libelle_reference: "naïve corrigée", motif_absence: null,
    horizon: 3, mois_origine: "2026-09", mois_cible: "2026-12",
    qualite: { figees_24m: 0, manquants_24m: 0, suspects_24m: 0 }, selectionnee: false,
  }) as Ligne;
const entites = entitesMarches(
  [{ market_id: 1, nom: "Kaya", region: "Centre-Nord", region_libelle: "Centre-Nord", latitude: 13, longitude: -1 }],
  [ligne(1)],
  "mil",
);

function survolable(valeur: boolean) {
  window.matchMedia = ((q: string) => ({ matches: valeur, media: q, addEventListener() {}, removeEventListener() {} })) as never;
}

beforeEach(() => {
  etat.cartes.length = 0;
  etat.echecConstructeur = false;
  etat.features = [{ properties: { id: 1 } }];
  push.mockClear();
  survolable(true);
});

const props = { entites, libelleCereale: "mil", etat: "modele" };

describe("CarteMarches : valeurs les plus récentes", () => {
  it("navigue vers la réunion courante après un changement de réunion, sans reconstruire la carte", () => {
    const { rerender } = render(<CarteMarches {...props} reunion="2026-10" />);
    rerender(<CarteMarches {...props} reunion="2026-11" />);
    expect(etat.cartes).toHaveLength(1);
    carte().emettre("click", { point: { x: 10, y: 10 } });
    expect(push).toHaveBeenCalledWith("/marches/1?reunion=2026-11");
  });
  it("applique les données au chargement", () => {
    render(<CarteMarches {...props} reunion={null} />);
    carte().emettre("load");
    expect(carte().sources.marches.setData).toHaveBeenCalled();
  });
});

describe("CarteMarches : indisponibilité", () => {
  it("une erreur de style ou de worker rend la carte indisponible, ferme la carte et prévient la page", () => {
    const rappel = vi.fn();
    render(<CarteMarches {...props} reunion={null} onIndisponible={rappel} />);
    carte().emettre("error", { error: new Error("worker"), sourceId: undefined });
    expect(screen.getByRole("status").textContent).toBe(
      "La carte ne peut pas s'afficher sur cet appareil ; la liste des marchés est affichée.",
    );
    expect(rappel).toHaveBeenCalledTimes(1);
    expect(carte().remove).toHaveBeenCalledTimes(1);
  });
  it("un contour absent est toléré", () => {
    const rappel = vi.fn();
    render(<CarteMarches {...props} reunion={null} onIndisponible={rappel} />);
    carte().emettre("error", { error: new Error("404"), sourceId: "pays" });
    expect(screen.queryByRole("status")).not.toBeInTheDocument();
    expect(rappel).not.toHaveBeenCalled();
  });
  it("un constructeur qui échoue (WebGL) rend aussi la carte indisponible", async () => {
    etat.echecConstructeur = true;
    const rappel = vi.fn();
    render(<CarteMarches {...props} reunion={null} onIndisponible={rappel} />);
    expect(await screen.findByRole("status")).toHaveTextContent("la liste des marchés est affichée");
    expect(rappel).toHaveBeenCalledTimes(1);
  });
});

describe("CarteMarches : info-bulle épinglée au toucher", () => {
  function epingler() {
    survolable(false);
    render(
      <div>
        <button>dehors</button>
        <CarteMarches {...props} reunion="2026-12" />
      </div>,
    );
    carte().emettre("click", { point: { x: 10, y: 10 } });
    expect(screen.getByRole("link", { name: "Ouvrir la fiche du marché" })).toHaveAttribute(
      "href",
      "/marches/1?reunion=2026-12",
    );
  }
  it("se ferme avec Échap", () => {
    epingler();
    fireEvent.keyDown(document, { key: "Escape" });
    expect(screen.queryByRole("link", { name: "Ouvrir la fiche du marché" })).not.toBeInTheDocument();
  });
  it("se ferme par un appui hors de la carte, pas dans l'info-bulle", () => {
    epingler();
    fireEvent.pointerDown(screen.getByRole("link", { name: "Ouvrir la fiche du marché" }));
    expect(screen.getByRole("link", { name: "Ouvrir la fiche du marché" })).toBeInTheDocument();
    fireEvent.pointerDown(screen.getByRole("button", { name: "dehors" }));
    expect(screen.queryByRole("link", { name: "Ouvrir la fiche du marché" })).not.toBeInTheDocument();
  });
});

// jsdom n'a pas de ResizeObserver : observateur factice, déclenché à la main avec la taille voulue du conteneur.
type Observateur = { rappel: () => void; cibles: Element[]; disconnect: ReturnType<typeof vi.fn<() => void>> };
const observateurs: Observateur[] = [];
class ResizeObserverFactice {
  o: Observateur;
  constructor(rappel: () => void) {
    this.o = { rappel, cibles: [], disconnect: vi.fn<() => void>() };
    observateurs.push(this.o);
  }
  observe(cible: Element) {
    this.o.cibles.push(cible);
  }
  unobserve() {}
  disconnect() {
    this.o.disconnect();
  }
}

function taille(element: Element, largeur: number, hauteur: number) {
  Object.defineProperty(element, "clientWidth", { configurable: true, value: largeur });
  Object.defineProperty(element, "clientHeight", { configurable: true, value: hauteur });
}

describe("CarteMarches : taille du conteneur (aperçu dessiné en bande au premier chargement)", () => {
  beforeEach(() => {
    observateurs.length = 0;
    vi.stubGlobal("ResizeObserver", ResizeObserverFactice);
    return () => vi.unstubAllGlobals();
  });
  const hote = () => document.querySelector('[role="img"]')!;
  const observateurDeLHote = () => observateurs.find((o) => o.cibles.includes(hote()))!;

  it("observe le conteneur de la carte et le libère au démontage", () => {
    const { unmount } = render(<CarteMarches {...props} reunion={null} compacte />);
    const o = observateurDeLHote();
    expect(o).toBeDefined();
    unmount();
    expect(o.disconnect).toHaveBeenCalled();
  });

  it("aperçu : un conteneur qui change de taille après la création redimensionne et recadre la carte", () => {
    render(<CarteMarches {...props} reunion={null} compacte />);
    carte().resize.mockClear();
    carte().fitBounds.mockClear();
    taille(hote(), 456, 286);
    act(() => observateurDeLHote().rappel());
    expect(carte().resize).toHaveBeenCalledTimes(1);
    expect(carte().fitBounds).toHaveBeenCalledWith(expect.anything(), expect.objectContaining({ duration: 0 }));
    // Même taille : rien à refaire.
    act(() => observateurDeLHote().rappel());
    expect(carte().resize).toHaveBeenCalledTimes(1);
  });

  it("conteneur encore sans taille (masqué) : la carte n'est pas redimensionnée", () => {
    render(<CarteMarches {...props} reunion={null} compacte />);
    carte().resize.mockClear();
    taille(hote(), 0, 286);
    act(() => observateurDeLHote().rappel());
    expect(carte().resize).not.toHaveBeenCalled();
  });

  it("carte complète : redimensionnée sans changer la vue choisie par l'utilisateur", () => {
    render(<CarteMarches {...props} reunion={null} />);
    carte().emettre("load");
    carte().resize.mockClear();
    carte().fitBounds.mockClear();
    taille(hote(), 900, 600);
    act(() => observateurDeLHote().rappel());
    expect(carte().resize).toHaveBeenCalledTimes(1);
    expect(carte().fitBounds).not.toHaveBeenCalled();
  });

  it("au chargement : taille relue et Burkina recadré avant de fixer le zoom minimal", () => {
    render(<CarteMarches {...props} reunion={null} compacte />);
    carte().emettre("load");
    const ordre = (f: ReturnType<typeof vi.fn>) => f.mock.invocationCallOrder[0];
    expect(ordre(carte().resize)).toBeLessThan(ordre(carte().fitBounds));
    expect(ordre(carte().fitBounds)).toBeLessThan(ordre(carte().setMinZoom));
  });
});
