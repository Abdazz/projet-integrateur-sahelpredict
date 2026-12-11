import { render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, test, vi } from "vitest";
import type { components } from "@/lib/api/types";

const post = vi.fn();
const patch = vi.fn();
const del = vi.fn();
const refresh = vi.fn();
vi.mock("@/lib/api/client", () => ({
  apiClient: {
    POST: (...a: unknown[]) => post(...a),
    PATCH: (...a: unknown[]) => patch(...a),
    DELETE: (...a: unknown[]) => del(...a),
  },
}));
vi.mock("next/navigation", () => ({ useRouter: () => ({ refresh }) }));

import { DialogueRefus } from "./DialogueRefus";
import { TableauComptes } from "./TableauComptes";

type Compte = components["schemas"]["CompteAdmin"];

function compte(surcharge: Partial<Compte> = {}): Compte {
  return {
    id: 7,
    nom: "Awa Ouedraogo",
    courriel: "awa@exemple.org",
    organisation: "ONG Sahel",
    fonction: "Analyste",
    motif: "Suivi des prix",
    statut: "actif",
    statut_libelle: "Actif",
    role: "utilisateur",
    role_libelle: "Utilisateur",
    cree_le: "2026-12-01T10:05:00Z",
    valide_le: "2026-12-02T09:00:00Z",
    refuse_le: null,
    motif_refus: null,
    suppression_demandee_le: null,
    ...surcharge,
  };
}

beforeEach(() => {
  for (const f of [post, patch, del, refresh]) f.mockReset();
});

describe("DialogueRefus", () => {
  function monter(onEnvoyer = vi.fn().mockResolvedValue(undefined)) {
    render(<DialogueRefus open nom="Awa Ouedraogo" onOpenChange={() => {}} onEnvoyer={onEnvoyer} />);
    return onEnvoyer;
  }

  test("refuse l'envoi d'un motif vide", async () => {
    const onEnvoyer = monter();
    await userEvent.click(screen.getByRole("button", { name: "Refuser la demande" }));
    expect(onEnvoyer).not.toHaveBeenCalled();
    expect(screen.getByRole("alert")).toHaveTextContent("Indiquez le motif du refus");
    expect(screen.getByLabelText(/Motif du refus/)).toHaveAttribute("aria-invalid", "true");
  });

  test("refuse un motif fait d'espaces", async () => {
    const onEnvoyer = monter();
    await userEvent.type(screen.getByLabelText(/Motif du refus/), "   ");
    await userEvent.click(screen.getByRole("button", { name: "Refuser la demande" }));
    expect(onEnvoyer).not.toHaveBeenCalled();
  });

  test("appelle l'envoi avec le motif saisi, sans espaces superflus", async () => {
    const onEnvoyer = monter();
    await userEvent.type(screen.getByLabelText(/Motif du refus/), "  Organisation inconnue ");
    await userEvent.click(screen.getByRole("button", { name: "Refuser la demande" }));
    expect(onEnvoyer).toHaveBeenCalledWith("Organisation inconnue");
  });

  test("compteur visible et limite de 500 caractères", async () => {
    monter();
    expect(screen.getByText(/0\s*\/\s*500/)).toBeInTheDocument();
    const champ = screen.getByLabelText(/Motif du refus/);
    expect(champ).toHaveAttribute("maxlength", "500");
    await userEvent.type(champ, "abc");
    expect(screen.getByText(/3\s*\/\s*500/)).toBeInTheDocument();
  });

  test("affiche l'erreur renvoyée par l'envoi et reste ouvert", async () => {
    monter(vi.fn().mockResolvedValue("Le motif est trop long."));
    await userEvent.type(screen.getByLabelText(/Motif du refus/), "x");
    await userEvent.click(screen.getByRole("button", { name: "Refuser la demande" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("Le motif est trop long.");
  });

  test("Échap ferme la boîte", async () => {
    const onOpenChange = vi.fn();
    render(<DialogueRefus open nom="Awa" onOpenChange={onOpenChange} onEnvoyer={vi.fn()} />);
    await userEvent.keyboard("{Escape}");
    expect(onOpenChange).toHaveBeenCalledWith(false);
  });
});

describe("TableauComptes", () => {
  test("présente les champs du compte et les actions du statut", () => {
    render(<TableauComptes comptes={[compte()]} moiCourriel="admin@exemple.org" />);
    expect(screen.getByText("Awa Ouedraogo")).toBeInTheDocument();
    expect(screen.getByText("awa@exemple.org")).toBeInTheDocument();
    expect(screen.getByText("ONG Sahel")).toBeInTheDocument();
    expect(screen.getByText("Suivi des prix")).toBeInTheDocument();
    expect(screen.getByText("Actif")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /^Désactiver/ })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /^Rendre administrateur/ })).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: /^Valider/ })).toBeNull();
  });

  test("le compte connecté n'a aucune action", () => {
    render(
      <TableauComptes
        comptes={[compte({ role: "administrateur", role_libelle: "Administrateur", courriel: "Admin@Exemple.org" })]}
        moiCourriel="admin@exemple.org"
      />,
    );
    expect(screen.queryByRole("button")).toBeNull();
  });

  test("valider : appelle l'API, annonce le résultat dans role=status et rafraîchit", async () => {
    post.mockResolvedValue({
      response: { ok: true, status: 200 },
      data: compte({ statut: "actif", statut_libelle: "Actif" }),
    });
    render(<TableauComptes comptes={[compte({ statut: "en_attente", statut_libelle: "En attente" })]} moiCourriel="a@b.c" />);
    await userEvent.click(screen.getByRole("button", { name: /^Valider/ }));
    expect(post).toHaveBeenCalledWith("/api/v1/admin/comptes/{compte_id}/valider", {
      params: { path: { compte_id: 7 } },
    });
    await waitFor(() => expect(screen.getByRole("status")).toHaveTextContent("Awa Ouedraogo"));
    expect(screen.getByRole("status")).toHaveTextContent("Actif");
    expect(refresh).toHaveBeenCalled();
  });

  test("un 409 de l'API est affiché tel quel dans role=alert, sans rafraîchir", async () => {
    post.mockResolvedValue({
      response: { ok: false, status: 409 },
      error: { detail: "Au moins un administrateur actif doit rester." },
    });
    render(<TableauComptes comptes={[compte({ statut: "desactive", statut_libelle: "Désactivé" })]} moiCourriel="a@b.c" />);
    await userEvent.click(screen.getByRole("button", { name: /^Réactiver/ }));
    expect(await screen.findByRole("alert")).toHaveTextContent("Au moins un administrateur actif doit rester.");
    expect(refresh).not.toHaveBeenCalled();
  });

  test("désactiver demande une confirmation explicite, puis appelle l'API", async () => {
    post.mockResolvedValue({ response: { ok: true, status: 200 }, data: compte({ statut: "desactive", statut_libelle: "Désactivé" }) });
    render(<TableauComptes comptes={[compte()]} moiCourriel="a@b.c" />);
    await userEvent.click(screen.getByRole("button", { name: /^Désactiver/ }));
    expect(post).not.toHaveBeenCalled();
    const boite = await screen.findByRole("dialog");
    expect(within(boite).getByRole("heading")).toHaveTextContent("Désactiver le compte de Awa Ouedraogo");
    expect(within(boite).getByText(/sessions/)).toBeInTheDocument();
    await userEvent.click(within(boite).getByRole("button", { name: "Confirmer la désactivation" }));
    expect(post).toHaveBeenCalledWith("/api/v1/admin/comptes/{compte_id}/desactiver", { params: { path: { compte_id: 7 } } });
    await waitFor(() => expect(refresh).toHaveBeenCalled());
  });

  test("annuler la confirmation n'appelle pas l'API", async () => {
    render(<TableauComptes comptes={[compte()]} moiCourriel="a@b.c" />);
    await userEvent.click(screen.getByRole("button", { name: /^Désactiver/ }));
    await userEvent.click(within(await screen.findByRole("dialog")).getByRole("button", { name: "Annuler" }));
    expect(post).not.toHaveBeenCalled();
    await waitFor(() => expect(screen.queryByRole("dialog")).toBeNull());
  });

  test("une erreur de l'API pendant une confirmation s'affiche dans la boîte (role=alert)", async () => {
    post.mockResolvedValue({
      response: { ok: false, status: 409 },
      error: { detail: "Au moins un administrateur actif doit rester." },
    });
    render(<TableauComptes comptes={[compte({ role: "administrateur", role_libelle: "Administrateur" })]} moiCourriel="a@b.c" />);
    await userEvent.click(screen.getByRole("button", { name: /^Désactiver/ }));
    const boite = await screen.findByRole("dialog");
    await userEvent.click(within(boite).getByRole("button", { name: "Confirmer la désactivation" }));
    expect(await within(boite).findByRole("alert")).toHaveTextContent("Au moins un administrateur actif doit rester.");
    expect(screen.getByRole("dialog")).toBeInTheDocument();
  });

  test("retirer le rôle : confirmation puis PATCH du rôle utilisateur", async () => {
    patch.mockResolvedValue({ response: { ok: true, status: 200 }, data: compte() });
    render(<TableauComptes comptes={[compte({ role: "administrateur", role_libelle: "Administrateur" })]} moiCourriel="a@b.c" />);
    await userEvent.click(screen.getByRole("button", { name: /^Retirer le rôle d'administrateur/ }));
    await userEvent.click(within(await screen.findByRole("dialog")).getByRole("button", { name: "Confirmer le retrait du rôle" }));
    expect(patch).toHaveBeenCalledWith("/api/v1/admin/comptes/{compte_id}/role", {
      params: { path: { compte_id: 7 } },
      body: { role: "utilisateur" },
    });
  });

  test("rendre administrateur : PATCH direct du rôle administrateur", async () => {
    patch.mockResolvedValue({ response: { ok: true, status: 200 }, data: compte({ role: "administrateur", role_libelle: "Administrateur" }) });
    render(<TableauComptes comptes={[compte()]} moiCourriel="a@b.c" />);
    await userEvent.click(screen.getByRole("button", { name: /^Rendre administrateur/ }));
    expect(patch).toHaveBeenCalledWith("/api/v1/admin/comptes/{compte_id}/role", {
      params: { path: { compte_id: 7 } },
      body: { role: "administrateur" },
    });
    await waitFor(() => expect(screen.getByRole("status")).toHaveTextContent("Administrateur"));
  });

  test("refuser : motif obligatoire, puis POST avec le motif", async () => {
    post.mockResolvedValue({ response: { ok: true, status: 200 }, data: compte({ statut: "refuse", statut_libelle: "Refusé" }) });
    render(<TableauComptes comptes={[compte({ statut: "en_attente", statut_libelle: "En attente" })]} moiCourriel="a@b.c" />);
    await userEvent.click(screen.getByRole("button", { name: /^Refuser/ }));
    const boite = await screen.findByRole("dialog");
    await userEvent.type(within(boite).getByLabelText(/Motif du refus/), "Organisation non reconnue");
    await userEvent.click(within(boite).getByRole("button", { name: "Refuser la demande" }));
    expect(post).toHaveBeenCalledWith("/api/v1/admin/comptes/{compte_id}/refuser", {
      params: { path: { compte_id: 7 } },
      body: { motif: "Organisation non reconnue" },
    });
    await waitFor(() => expect(refresh).toHaveBeenCalled());
  });

  test("supprimer : confirmation, DELETE, annonce de la suppression", async () => {
    del.mockResolvedValue({ response: { ok: true, status: 204 } });
    render(<TableauComptes comptes={[compte({ statut: "refuse", statut_libelle: "Refusé" })]} moiCourriel="a@b.c" />);
    await userEvent.click(screen.getByRole("button", { name: /^Supprimer le compte/ }));
    const boite = await screen.findByRole("dialog");
    expect(within(boite).getByText(/irréversible/)).toBeInTheDocument();
    await userEvent.click(within(boite).getByRole("button", { name: "Confirmer la suppression" }));
    expect(del).toHaveBeenCalledWith("/api/v1/admin/comptes/{compte_id}", { params: { path: { compte_id: 7 } } });
    await waitFor(() => expect(screen.getByRole("status")).toHaveTextContent(/supprimé/));
  });

  test("panne réseau : message de connexion dans role=alert", async () => {
    post.mockRejectedValue(new TypeError("fetch failed"));
    render(<TableauComptes comptes={[compte({ statut: "desactive", statut_libelle: "Désactivé" })]} moiCourriel="a@b.c" />);
    await userEvent.click(screen.getByRole("button", { name: /^Réactiver/ }));
    expect(await screen.findByRole("alert")).toHaveTextContent("Connexion impossible");
  });

  test("liste vide", () => {
    render(<TableauComptes comptes={[]} moiCourriel="a@b.c" />);
    expect(screen.getByText("Aucun compte ne correspond à ces critères.")).toBeInTheDocument();
  });
});
