import { apiClient } from "@/lib/api/client";
import { MESSAGE_RESEAU } from "@/lib/api/erreurs";
import { messageReponse } from "@/lib/api/messages";
import type { components } from "@/lib/api/types";
import { erreurObligatoire } from "@/lib/validation";

export type CompteAdmin = components["schemas"]["CompteAdmin"];
export type LienAcces = components["schemas"]["LienAccesSortie"];
export type CreationCompte = components["schemas"]["CreationCompteEntree"];

export type Action =
  | "valider"
  | "refuser"
  | "desactiver"
  | "reactiver"
  | "promouvoir"
  | "retrograder"
  | "lien"
  | "supprimer";

/** Actions qui changent le statut ou le rôle d'un compte (« lien » passe par `creerLien`). */
export type ActionStatut = Exclude<Action, "lien">;

/** Libellés des boutons (fixés par le cahier des charges ; les statuts et rôles viennent de l'API). */
export const LIBELLES_ACTIONS: Record<Action, string> = {
  valider: "Valider",
  refuser: "Refuser",
  desactiver: "Désactiver",
  reactiver: "Réactiver",
  promouvoir: "Rendre administrateur",
  retrograder: "Retirer le rôle d'administrateur",
  lien: "Nouveau lien d'accès",
  supprimer: "Supprimer le compte",
};

/** Actions qui exigent une confirmation explicite avant l'envoi. */
export const ACTIONS_CONFIRMEES: readonly Action[] = ["desactiver", "retrograder", "supprimer"];

/**
 * Actions proposées pour un compte. Le serveur reste juge : un refus (409, 403...) est affiché tel quel.
 * Pour son propre compte, ni désactivation, ni retrait du rôle, ni nouveau lien d'accès, ni suppression.
 */
export function actionsPossibles(compte: CompteAdmin, moiId: number): Action[] {
  const soi = compte.id === moiId;
  const actions: Action[] = [];
  switch (compte.statut) {
    case "en_attente":
      actions.push("valider", "refuser");
      break;
    case "actif":
      if (!soi) actions.push("desactiver");
      if (compte.role === "administrateur") {
        if (!soi) actions.push("retrograder");
      } else {
        actions.push("promouvoir");
      }
      if (!soi) actions.push("lien");
      if (compte.suppression_demandee_le && !soi) actions.push("supprimer");
      break;
    case "desactive":
      actions.push("reactiver");
      if (!soi) actions.push("supprimer");
      break;
    case "refuse":
      if (!soi) actions.push("supprimer");
      break;
  }
  return actions;
}

export type Resultat = { ok: true; message: string } | { ok: false; message: string };

const NBSP = " ";

/**
 * Envoie une action par le relais de même origine (`apiClient`). L'API renvoie le compte mis à jour (ou 204
 * pour la suppression) : le message de succès est composé à partir des libellés de statut et de rôle qu'elle fournit.
 */
export async function envoyerAction(action: ActionStatut, compte: CompteAdmin, motif?: string): Promise<Resultat> {
  const params = { params: { path: { compte_id: compte.id } } };
  try {
    switch (action) {
      case "valider":
      case "desactiver":
      case "reactiver": {
        const chemin = {
          valider: "/api/v1/admin/comptes/{compte_id}/valider",
          desactiver: "/api/v1/admin/comptes/{compte_id}/desactiver",
          reactiver: "/api/v1/admin/comptes/{compte_id}/reactiver",
        } as const;
        const { response, data, error } = await apiClient.POST(chemin[action], params);
        return response.ok ? { ok: true, message: messageAction(action, data ?? compte) } : { ok: false, message: messageReponse(response.status, error) };
      }
      case "refuser": {
        const { response, data, error } = await apiClient.POST("/api/v1/admin/comptes/{compte_id}/refuser", {
          ...params,
          body: { motif: motif ?? "" },
        });
        return response.ok ? { ok: true, message: messageAction(action, data ?? compte) } : { ok: false, message: messageReponse(response.status, error) };
      }
      case "promouvoir":
      case "retrograder": {
        const { response, data, error } = await apiClient.PATCH("/api/v1/admin/comptes/{compte_id}/role", {
          ...params,
          body: { role: action === "promouvoir" ? "administrateur" : "utilisateur" },
        });
        const c = data ?? compte;
        return response.ok
          ? { ok: true, message: messageAction(action, c) }
          : { ok: false, message: messageReponse(response.status, error) };
      }
      case "supprimer": {
        const { response, error } = await apiClient.DELETE("/api/v1/admin/comptes/{compte_id}", params);
        return response.ok
          ? { ok: true, message: messageAction(action, compte) }
          : { ok: false, message: messageReponse(response.status, error) };
      }
    }
  } catch {
    return { ok: false, message: MESSAGE_RESEAU };
  }
}

/** Message de succès, court et homogène (l'API ne renvoie que le compte mis à jour). */
export function messageAction(action: ActionStatut, c: CompteAdmin): string {
  switch (action) {
    case "valider":
      return `Demande de ${c.nom} validée.`;
    case "refuser":
      return `Demande de ${c.nom} refusée.`;
    case "desactiver":
      return `Compte de ${c.nom} désactivé.`;
    case "reactiver":
      return `Compte de ${c.nom} réactivé.`;
    case "promouvoir":
      return `${c.nom} a maintenant le rôle${NBSP}: ${c.role_libelle}.`;
    case "retrograder":
      return `${c.nom} a maintenant le rôle${NBSP}: ${c.role_libelle}.`;
    case "supprimer":
      return `Compte de ${c.nom} supprimé.`;
  }
}

/** Fin du nom accessible d'un bouton d'action, après son libellé visible (qui doit en rester le début). */
export function suffixeNomAccessible(action: Action, nom: string): string {
  switch (action) {
    case "valider":
    case "refuser":
      return ` la demande de ${nom}`;
    case "desactiver":
    case "reactiver":
      return ` le compte de ${nom}`;
    case "promouvoir":
      return `${NBSP}: ${nom}`;
    case "retrograder":
      return ` à ${nom}`;
    case "lien":
      return ` pour ${nom}`;
    case "supprimer":
      return ` de ${nom}`;
  }
}

/** Mention affichée avec tout lien d'accès remis à l'administrateur. */
export const MENTION_LIEN =
  "Lien personnel, à usage unique, valable 72\u00a0heures\u00a0: transmettez-le à la personne par vos propres moyens.";
export const MENTION_COURRIEL = "Il lui a aussi été envoyé par courriel.";

export type ResultatLien = { ok: true; lien: LienAcces } | { ok: false; message: string };

export type ChampCreation = "courriel" | "nom" | "organisation" | "fonction";

const MOTIF_COURRIEL = /^[^\s@]+@[^\s@]+\.[^\s@]{2,}$/;

/** Contrôles du formulaire de création (le serveur reste juge : ses refus 409 et 422 sont affichés tels quels). */
export function erreursCreation(v: CreationCompte): Partial<Record<ChampCreation, string>> {
  const erreurs: Partial<Record<ChampCreation, string>> = {};
  const courriel = v.courriel.trim();
  if (courriel === "") erreurs.courriel = "Renseignez l'adresse de courriel.";
  else if (!MOTIF_COURRIEL.test(courriel)) {
    erreurs.courriel = "Saisissez une adresse valide, par exemple prenom.nom@organisation.org.";
  }
  for (const champ of ["nom", "organisation", "fonction"] as const) {
    const e = erreurObligatoire(v[champ]);
    if (e) erreurs[champ] = e;
  }
  return erreurs;
}

/** Crée un compte actif sur invitation ; l'API renvoie, une seule fois, son lien d'accès. */
export async function creerCompte(v: CreationCompte): Promise<ResultatLien> {
  const body: CreationCompte = {
    courriel: v.courriel.trim(),
    nom: v.nom.trim(),
    organisation: v.organisation.trim(),
    fonction: v.fonction.trim(),
    role: v.role,
  };
  try {
    const { response, data, error } = await apiClient.POST("/api/v1/admin/comptes", { body });
    return response.ok && data ? { ok: true, lien: data } : { ok: false, message: messageReponse(response.status, error) };
  } catch {
    return { ok: false, message: MESSAGE_RESEAU };
  }
}

/** Nouveau lien d'accès pour un compte actif (les liens précédents deviennent invalides). */
export async function creerLien(compteId: number): Promise<ResultatLien> {
  try {
    const { response, data, error } = await apiClient.POST("/api/v1/admin/comptes/{compte_id}/lien", {
      params: { path: { compte_id: compteId } },
    });
    return response.ok && data ? { ok: true, lien: data } : { ok: false, message: messageReponse(response.status, error) };
  } catch {
    return { ok: false, message: MESSAGE_RESEAU };
  }
}

/** Borne de `page` : au-delà, l'API répondrait 422. */
const PAGE_MAX = 10_000;

export const STATUTS = ["en_attente", "actif", "desactive", "refuse"] as const;
export type Statut = (typeof STATUTS)[number];

export type ParametresComptes = {
  statut?: Statut;
  suppression: boolean;
  recherche: string;
  page: number;
};

type Brut = Record<string, string | string[] | undefined>;

function premier(v: string | string[] | undefined): string | undefined {
  return Array.isArray(v) ? v[0] : v;
}

/** Paramètres d'adresse de la page, validés (valeurs inconnues ignorées ; la suppression demandée prime sur le statut). */
export function lireParametres(brut: Brut): ParametresComptes {
  const suppression = premier(brut.suppression_demandee) === "true";
  const statutBrut = premier(brut.statut);
  const statut = !suppression && (STATUTS as readonly string[]).includes(statutBrut ?? "") ? (statutBrut as Statut) : undefined;
  const recherche = (premier(brut.recherche) ?? "").trim().slice(0, 200);
  const n = Number.parseInt(premier(brut.page) ?? "", 10);
  return { statut, suppression, recherche, page: Number.isInteger(n) && n >= 1 ? Math.min(n, PAGE_MAX) : 1 };
}

/** Adresse de la page pour des paramètres donnés (page 1 omise). */
export function adresseComptes(p: ParametresComptes): string {
  const q = new URLSearchParams();
  if (p.suppression) q.set("suppression_demandee", "true");
  else if (p.statut) q.set("statut", p.statut);
  if (p.recherche) q.set("recherche", p.recherche);
  if (p.page > 1) q.set("page", String(p.page));
  const s = q.toString();
  return s ? `/admin/comptes?${s}` : "/admin/comptes";
}
