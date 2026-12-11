import { render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, test, vi } from "vitest";
import type { components } from "@/lib/api/types";

const PATCH = vi.fn();
const DELETE = vi.fn();
const PUT = vi.fn();
const POST = vi.fn();
const refresh = vi.fn();
vi.mock("@/lib/api/client", () => ({
  apiClient: {
    PATCH: (...a: unknown[]) => PATCH(...a),
    DELETE: (...a: unknown[]) => DELETE(...a),
    PUT: (...a: unknown[]) => PUT(...a),
    POST: (...a: unknown[]) => POST(...a),
  },
}));
vi.mock("next/navigation", () => ({ useRouter: () => ({ refresh }) }));

import { CompteContenu } from "./CompteContenu";

type Compte = components["schemas"]["CompteSortie"];
type Favori = components["schemas"]["FavoriSortie"];

const COMPTE: Compte = {
  id: 7,
  nom: "Awa Ouedraogo",
  courriel: "awa@exemple.org",
  organisation: "ONG Sahel",
  fonction: "Analyste",
  role: "utilisateur",
  statut: "actif",
  theme: "systeme",
  notifications_publication: false,
} as Compte;

const FAVORIS: Favori[] = [
  { market_id: 2, marche: "Dori", region: "Sahel", region_libelle: "Sahel", cree_le: "2026-12-01T10:00:00Z" },
  { market_id: 1, marche: "Kaya", region: "Centre-Nord", region_libelle: "Centre-Nord", cree_le: "2026-12-02T10:00:00Z" },
];

const CASE = "Recevoir un courriel à chaque nouvelle publication";

beforeEach(() => {
  for (const f of [PATCH, DELETE, PUT, POST, refresh]) f.mockReset();
});

function monter(compte: Partial<Compte> = {}, favoris: Favori[] | null = FAVORIS) {
  return render(<CompteContenu compte={{ ...COMPTE, ...compte }} favoris={favoris} />);
}

describe("courriels non en service", () => {
  const AVIS = "Les courriels ne sont pas encore en service\u00a0: votre choix s'appliquera aux publications qui suivront leur mise en service.";
  test("avis dans la section notifications, case toujours utilisable", () => {
    const { container } = render(<CompteContenu compte={COMPTE} favoris={FAVORIS} courrielsActifs={false} />);
    const section = container.querySelector("section#notifications") as HTMLElement;
    expect(within(section).getByText((_, el) => el?.tagName === "P" && el.textContent === AVIS)).toBeInTheDocument();
    expect(within(section).getByRole("checkbox", { name: CASE })).toBeEnabled();
  });
  test("courriels en service (ou état inconnu) : aucun avis", () => {
    monter();
    expect(screen.queryByText(/pas encore en service/)).toBeNull();
  });
});

describe("section « Notifications et marchés suivis »", () => {
  test("section id=notifications ; case décochée par défaut, décrite (contenu, fréquence, désabonnement)", () => {
    const { container } = monter();
    const section = container.querySelector("section#notifications") as HTMLElement;
    expect(section).not.toBeNull();
    expect(within(section).getByRole("heading", { name: "Notifications et marchés suivis" })).toBeInTheDocument();
    const caseNotif = screen.getByRole("checkbox", { name: CASE });
    expect(caseNotif).not.toBeChecked();
    expect(caseNotif).toHaveAccessibleDescription(/chaque publication/);
    expect(caseNotif).toHaveAccessibleDescription(/un clic/);
  });

  test("cocher : PATCH /moi avec la préférence, confirmation annoncée", async () => {
    PATCH.mockResolvedValue({ response: { ok: true, status: 200 }, data: { ...COMPTE, notifications_publication: true } });
    monter();
    await userEvent.click(screen.getByRole("checkbox", { name: CASE }));
    expect(PATCH).toHaveBeenCalledWith("/api/v1/moi", { body: { notifications_publication: true } });
    expect(screen.getByRole("checkbox", { name: CASE })).toBeChecked();
    await waitFor(() => expect(screen.getByText(/Vous recevrez un courriel à chaque publication/)).toBeInTheDocument());
  });

  test("décocher une préférence vraie : PATCH avec faux", async () => {
    PATCH.mockResolvedValue({ response: { ok: true, status: 200 } });
    monter({ notifications_publication: true });
    const caseNotif = screen.getByRole("checkbox", { name: CASE });
    expect(caseNotif).toBeChecked();
    await userEvent.click(caseNotif);
    expect(PATCH).toHaveBeenCalledWith("/api/v1/moi", { body: { notifications_publication: false } });
    await waitFor(() => expect(screen.getByText(/Vous ne recevrez plus de courriel/)).toBeInTheDocument());
  });

  test("échec : case revenue à l'état initial, message de l'API en alerte", async () => {
    PATCH.mockResolvedValue({ response: { ok: false, status: 422 }, error: { detail: "Valeur refusée." } });
    monter();
    await userEvent.click(screen.getByRole("checkbox", { name: CASE }));
    await waitFor(() => expect(screen.getByRole("alert")).toHaveTextContent("Valeur refusée."));
    expect(screen.getByRole("checkbox", { name: CASE })).not.toBeChecked();
  });

  test("liste des marchés suivis : lien vers la fiche ; « Ne plus suivre » envoie DELETE et retire la ligne", async () => {
    DELETE.mockResolvedValue({ response: { ok: true, status: 204 } });
    monter();
    const liste = screen.getByRole("list", { name: "Marchés suivis" });
    expect(within(liste).getByRole("link", { name: "Dori" })).toHaveAttribute("href", "/marches/2");
    await userEvent.click(within(liste).getByRole("button", { name: "Ne plus suivre Kaya" }));
    expect(DELETE).toHaveBeenCalledWith("/api/v1/favoris/{market_id}", { params: { path: { market_id: 1 } } });
    await waitFor(() => expect(within(liste).queryByRole("link", { name: "Kaya" })).not.toBeInTheDocument());
    expect(within(liste).getByRole("link", { name: "Dori" })).toBeInTheDocument();
    expect(screen.getByText("Kaya n'est plus suivi.")).toBeInTheDocument();
    // Le focus passe au marché restant plutôt que de se perdre.
    await waitFor(() => expect(screen.getByRole("button", { name: "Ne plus suivre Dori" })).toHaveFocus());
    expect(refresh).toHaveBeenCalled();
  });

  test("retraits successifs vers le même voisin : le focus revient chaque fois sur lui (jamais sur body)", async () => {
    DELETE.mockResolvedValue({ response: { ok: true, status: 204 } });
    const trois: Favori[] = [
      { market_id: 3, marche: "Boromo", region: "Boucle du Mouhoun", region_libelle: "Boucle du Mouhoun", cree_le: "2026-12-01T10:00:00Z" },
      ...FAVORIS,
    ];
    monter({}, trois);
    await userEvent.click(screen.getByRole("button", { name: "Ne plus suivre Boromo" }));
    await waitFor(() => expect(screen.getByRole("button", { name: "Ne plus suivre Dori" })).toHaveFocus());
    await userEvent.click(screen.getByRole("button", { name: "Ne plus suivre Kaya" }));
    await waitFor(() => expect(screen.queryByRole("link", { name: "Kaya" })).not.toBeInTheDocument());
    await waitFor(() => expect(screen.getByRole("button", { name: "Ne plus suivre Dori" })).toHaveFocus());
  });

  test("« Ne plus suivre » en échec : la ligne reste, message en alerte", async () => {
    DELETE.mockResolvedValue({ response: { ok: false, status: 404 }, error: { detail: "Marché inconnu" } });
    monter();
    await userEvent.click(screen.getByRole("button", { name: "Ne plus suivre Dori" }));
    await waitFor(() => expect(screen.getByRole("alert")).toHaveTextContent("Marché inconnu"));
    expect(screen.getByRole("link", { name: "Dori" })).toBeInTheDocument();
  });

  test("aucun marché suivi : explication ; liste indisponible : message", () => {
    const { unmount } = monter({}, []);
    expect(screen.getByText(/Vous ne suivez aucun marché/)).toBeInTheDocument();
    unmount();
    monter({}, null);
    expect(screen.getByText(/momentanément indisponible/)).toBeInTheDocument();
  });
});
