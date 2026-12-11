import { render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, test, vi } from "vitest";
import type { components } from "@/lib/api/types";

const post = vi.fn();
const refresh = vi.fn();
vi.mock("@/lib/api/client", () => ({
  apiClient: { POST: (...a: unknown[]) => post(...a), PATCH: vi.fn(), DELETE: vi.fn() },
}));
vi.mock("next/navigation", () => ({ useRouter: () => ({ refresh }) }));

import { CreationCompte } from "./CreationCompte";
import { PanneauLien } from "./PanneauLien";
import { TableauComptes } from "./TableauComptes";

type Compte = components["schemas"]["CompteAdmin"];
type Lien = components["schemas"]["LienAccesSortie"];

const NBSP = " ";
const MENTION = `Lien personnel, à usage unique, valable 72${NBSP}heures${NBSP}: transmettez-le à la personne par vos propres moyens.`;
const ADRESSE = "https://sahelpredict.exemple.org/reinitialiser?jeton=AbCdEf0123456789AbCdEf0123456789AbCdEf0123";

function compte(surcharge: Partial<Compte> = {}): Compte {
  return {
    id: 9,
    nom: "Xavier Kaboré",
    courriel: "xavier@ong.org",
    organisation: "ONG Sahel",
    fonction: "Analyste",
    motif: "Compte créé sur invitation",
    statut: "actif",
    statut_libelle: "Actif",
    role: "utilisateur",
    role_libelle: "Utilisateur",
    cree_le: "2026-12-11T10:00:00Z",
    valide_le: "2026-12-11T10:00:00Z",
    refuse_le: null,
    motif_refus: null,
    suppression_demandee_le: null,
    ...surcharge,
  };
}

function lien(surcharge: Partial<Lien> = {}): Lien {
  return { compte: compte(), lien: ADRESSE, lien_expire_le: "2026-12-14T10:00:00Z", courriel_envoye: true, ...surcharge };
}

const ecrire = vi.fn();

beforeEach(() => {
  post.mockReset();
  refresh.mockReset();
  ecrire.mockReset();
  ecrire.mockResolvedValue(undefined);
  Object.defineProperty(navigator, "clipboard", { value: { writeText: ecrire }, configurable: true });
});

afterEach(() => {
  Reflect.deleteProperty(navigator, "clipboard");
});

/** Élément dont le texte commence par `debut`, puis comparaison exacte (espaces insécables comprises). */
function texteExact(conteneur: HTMLElement, attendu: string) {
  const debut = attendu.slice(0, 20);
  const el = within(conteneur).getByText((_, n) => n?.tagName === "P" && (n.textContent ?? "").startsWith(debut));
  expect(el.textContent).toBe(attendu);
}

async function ouvrirFormulaire() {
  render(<CreationCompte />);
  await userEvent.click(screen.getByRole("button", { name: "Créer un compte" }));
  return screen.findByRole("dialog");
}

async function remplir(boite: HTMLElement, valeurs: Partial<Record<"courriel" | "nom" | "organisation" | "fonction", string>> = {}) {
  const v = { courriel: "xavier@ong.org", nom: "Xavier Kaboré", organisation: "ONG Sahel", fonction: "Analyste", ...valeurs };
  if (v.courriel) await userEvent.type(within(boite).getByLabelText("Adresse de courriel"), v.courriel);
  if (v.nom) await userEvent.type(within(boite).getByLabelText("Nom et prénom"), v.nom);
  if (v.organisation) await userEvent.type(within(boite).getByLabelText("Organisation"), v.organisation);
  if (v.fonction) await userEvent.type(within(boite).getByLabelText("Fonction"), v.fonction);
}

describe("CreationCompte", () => {
  test("le bouton ouvre un formulaire : courriel, nom, organisation, fonction, rôle", async () => {
    const boite = await ouvrirFormulaire();
    expect(within(boite).getByRole("heading", { name: "Créer un compte" })).toBeInTheDocument();
    expect(within(boite).getByLabelText("Adresse de courriel")).toHaveAttribute("type", "email");
    expect(within(boite).getByLabelText("Nom et prénom")).toHaveAttribute("maxlength", "200");
    expect(within(boite).getByLabelText("Organisation")).toBeInTheDocument();
    expect(within(boite).getByLabelText("Fonction")).toBeInTheDocument();
    const role = within(boite).getByRole("radiogroup", { name: "Rôle" });
    expect(within(role).getByRole("radio", { name: /^Utilisateur/ })).toBeChecked();
    expect(within(role).getByRole("radio", { name: /^Administrateur/ })).not.toBeChecked();
  });

  test("champs vides : erreurs sous les champs, focus sur le premier, aucun appel", async () => {
    const boite = await ouvrirFormulaire();
    await userEvent.click(within(boite).getByRole("button", { name: "Créer le compte" }));
    expect(post).not.toHaveBeenCalled();
    const courriel = within(boite).getByLabelText("Adresse de courriel");
    expect(courriel).toHaveAttribute("aria-invalid", "true");
    await waitFor(() => expect(courriel).toHaveFocus());
    expect(within(boite).getByText("Renseignez l'adresse de courriel.")).toBeInTheDocument();
    expect(within(boite).getAllByText("Renseignez ce champ.")).toHaveLength(3);
  });

  test("courriel invalide : message sous le champ", async () => {
    const boite = await ouvrirFormulaire();
    await remplir(boite, { courriel: "pas-un-courriel" });
    await userEvent.click(within(boite).getByRole("button", { name: "Créer le compte" }));
    expect(post).not.toHaveBeenCalled();
    expect(within(boite).getByText(/Saisissez une adresse valide/)).toBeInTheDocument();
  });

  test("création réussie : POST, puis panneau qui affiche le lien une fois, mentions et copie", async () => {
    post.mockResolvedValue({ response: { ok: true, status: 201 }, data: lien() });
    const boite = await ouvrirFormulaire();
    await remplir(boite);
    await userEvent.click(within(boite).getByRole("radio", { name: /^Administrateur/ }));
    await userEvent.click(within(boite).getByRole("button", { name: "Créer le compte" }));
    expect(post).toHaveBeenCalledWith("/api/v1/admin/comptes", {
      body: { courriel: "xavier@ong.org", nom: "Xavier Kaboré", organisation: "ONG Sahel", fonction: "Analyste", role: "administrateur" },
    });
    const champ = await within(boite).findByLabelText("Lien d'accès de Xavier Kaboré");
    expect(champ).toHaveValue(ADRESSE);
    expect(champ).toHaveAttribute("readonly");
    expect(within(boite).getByRole("heading")).toHaveTextContent("Compte créé pour Xavier Kaboré");
    texteExact(boite, MENTION);
    expect(within(boite).getByText("Il lui a aussi été envoyé par courriel.")).toBeInTheDocument();
    expect(within(boite).queryByLabelText("Adresse de courriel")).toBeNull();
    expect(refresh).toHaveBeenCalled();
    const copier = within(boite).getByRole("button", { name: "Copier le lien" });
    await waitFor(() => expect(copier).toHaveFocus());
    await userEvent.click(copier);
    expect(ecrire).toHaveBeenCalledWith(ADRESSE);
    expect(await within(boite).findByText("Lien copié.")).toBeInTheDocument();
  });

  test("courriels désactivés : pas de mention d'envoi par courriel", async () => {
    post.mockResolvedValue({ response: { ok: true, status: 201 }, data: lien({ courriel_envoye: false }) });
    const boite = await ouvrirFormulaire();
    await remplir(boite);
    await userEvent.click(within(boite).getByRole("button", { name: "Créer le compte" }));
    await within(boite).findByLabelText("Lien d'accès de Xavier Kaboré");
    texteExact(boite, MENTION);
    expect(within(boite).queryByText(/envoyé par courriel/)).toBeNull();
  });

  test("fermer le panneau : le lien n'est plus affiché, le formulaire revient vide", async () => {
    post.mockResolvedValue({ response: { ok: true, status: 201 }, data: lien() });
    const boite = await ouvrirFormulaire();
    await remplir(boite);
    await userEvent.click(within(boite).getByRole("button", { name: "Créer le compte" }));
    await within(boite).findByLabelText("Lien d'accès de Xavier Kaboré");
    await userEvent.click(within(boite).getByRole("button", { name: "Fermer" }));
    await waitFor(() => expect(screen.queryByRole("dialog")).toBeNull());
    expect(screen.queryByDisplayValue(ADRESSE)).toBeNull();
    await userEvent.click(screen.getByRole("button", { name: "Créer un compte" }));
    const nouvelle = await screen.findByRole("dialog");
    expect(within(nouvelle).getByLabelText("Adresse de courriel")).toHaveValue("");
  });

  test("409 de l'API : message affiché dans le formulaire, qui reste ouvert", async () => {
    post.mockResolvedValue({ response: { ok: false, status: 409 }, error: { detail: "Un compte existe déjà pour xavier@ong.org." } });
    const boite = await ouvrirFormulaire();
    await remplir(boite);
    await userEvent.click(within(boite).getByRole("button", { name: "Créer le compte" }));
    expect(await within(boite).findByRole("alert")).toHaveTextContent("Un compte existe déjà pour xavier@ong.org.");
    expect(within(boite).getByLabelText("Adresse de courriel")).toHaveValue("xavier@ong.org");
    expect(refresh).not.toHaveBeenCalled();
  });

  test("Échap ferme le formulaire", async () => {
    await ouvrirFormulaire();
    await userEvent.keyboard("{Escape}");
    await waitFor(() => expect(screen.queryByRole("dialog")).toBeNull());
  });
});

describe("PanneauLien", () => {
  test("copie impossible : le lien est sélectionné et la marche à suivre annoncée", async () => {
    ecrire.mockRejectedValue(new Error("refus"));
    render(<PanneauLien resultat={lien()} />);
    await userEvent.click(screen.getByRole("button", { name: "Copier le lien" }));
    expect(await screen.findByText(/Copie automatique impossible/)).toBeInTheDocument();
    const champ = screen.getByLabelText("Lien d'accès de Xavier Kaboré") as HTMLInputElement;
    expect(champ.selectionStart).toBe(0);
    expect(champ.selectionEnd).toBe(ADRESSE.length);
  });

  test("affiche l'échéance du lien", () => {
    render(<PanneauLien resultat={lien()} />);
    texteExact(document.body, `Valable jusqu'au 14 décembre 2026 à 10${NBSP}h${NBSP}00.`);
  });
});

describe("TableauComptes : nouveau lien d'accès", () => {
  test("confirmation, POST, puis panneau du lien", async () => {
    post.mockResolvedValue({ response: { ok: true, status: 200 }, data: lien({ courriel_envoye: false }) });
    render(<TableauComptes comptes={[compte()]} moiCourriel="admin@sp.org" />);
    await userEvent.click(screen.getByRole("button", { name: /^Nouveau lien d'accès/ }));
    expect(post).not.toHaveBeenCalled();
    const boite = await screen.findByRole("dialog");
    expect(within(boite).getByRole("heading").textContent).toBe(`Créer un nouveau lien d'accès pour Xavier Kaboré${NBSP}?`);
    expect(within(boite).getByText(/cessera de fonctionner/)).toBeInTheDocument();
    await userEvent.click(within(boite).getByRole("button", { name: "Créer le lien" }));
    expect(post).toHaveBeenCalledWith("/api/v1/admin/comptes/{compte_id}/lien", { params: { path: { compte_id: 9 } } });
    expect(await within(boite).findByLabelText("Lien d'accès de Xavier Kaboré")).toHaveValue(ADRESSE);
    texteExact(boite, MENTION);
    expect(within(boite).queryByText(/envoyé par courriel/)).toBeNull();
    await userEvent.click(within(boite).getByRole("button", { name: "Fermer" }));
    await waitFor(() => expect(screen.queryByRole("dialog")).toBeNull());
    expect(screen.queryByDisplayValue(ADRESSE)).toBeNull();
  });

  test("annuler n'appelle pas l'API", async () => {
    render(<TableauComptes comptes={[compte()]} moiCourriel="admin@sp.org" />);
    await userEvent.click(screen.getByRole("button", { name: /^Nouveau lien d'accès/ }));
    await userEvent.click(within(await screen.findByRole("dialog")).getByRole("button", { name: "Annuler" }));
    expect(post).not.toHaveBeenCalled();
  });

  test("409 de l'API : message dans la boîte", async () => {
    post.mockResolvedValue({ response: { ok: false, status: 409 }, error: { detail: "Lien possible seulement pour un compte actif." } });
    render(<TableauComptes comptes={[compte()]} moiCourriel="admin@sp.org" />);
    await userEvent.click(screen.getByRole("button", { name: /^Nouveau lien d'accès/ }));
    const boite = await screen.findByRole("dialog");
    await userEvent.click(within(boite).getByRole("button", { name: "Créer le lien" }));
    expect(await within(boite).findByRole("alert")).toHaveTextContent("Lien possible seulement pour un compte actif.");
  });

  test("pas de nouveau lien pour un compte non actif ni pour soi", () => {
    render(
      <TableauComptes
        comptes={[
          compte({ id: 1, statut: "desactive", statut_libelle: "Désactivé", courriel: "d@x.org" }),
          compte({ id: 2, courriel: "admin@sp.org", role: "administrateur", role_libelle: "Administrateur" }),
        ]}
        moiCourriel="admin@sp.org"
      />,
    );
    expect(screen.queryByRole("button", { name: /^Nouveau lien d'accès/ })).toBeNull();
  });
});
