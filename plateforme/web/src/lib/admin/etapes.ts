import { messageApi } from "@/lib/api/messages";
import type { components } from "@/lib/api/types";

export type EtapeSortie = components["schemas"]["EtapeSortie"];
export type TravailSortie = components["schemas"]["TravailSortie"];
export type PublicationAdmin = components["schemas"]["PublicationAdmin"];
export type PublicationDetail = components["schemas"]["PublicationDetail"];

const NBSP = " ";

/** Statuts d'étape qui closent une étape (codes de l'API ; les libellés viennent de l'API). */
const CLOSES = new Set(["ok", "ignoree", "echec"]);

/**
 * Résumé des étapes d'un travail de préparation : code de l'étape en cours (ou `null`), nombre d'étapes
 * terminées (`ok` ou `ignoree`), première étape en échec, et `fini` quand plus aucune étape n'est à faire
 * ni en cours (publication faite ou abandonnée) ou qu'une étape a échoué. Un brouillon qui attend sa
 * relecture n'est donc pas « fini » : son étape courante est la relecture. Le sondage, lui, suit le
 * `statut` du travail (voir `SuiviEtapes`).
 */
export function resumeEtapes(etapes: EtapeSortie[]): {
  courante: string | null;
  terminees: number;
  echec: EtapeSortie | null;
  fini: boolean;
} {
  const echec = etapes.find((e) => e.statut === "echec") ?? null;
  const courante = echec ? null : (etapes.find((e) => e.statut === "en_cours")?.code ?? null);
  const terminees = etapes.filter((e) => e.statut === "ok" || e.statut === "ignoree").length;
  const fini = echec !== null || (etapes.length > 0 && etapes.every((e) => CLOSES.has(e.statut)));
  return { courante, terminees, echec, fini };
}

/** Raison affichée tant que la case de prise de connaissance n'est pas cochée. */
export const MESSAGE_ACQUITTEMENT = `Des contrôles sont à examiner${NBSP}: cochez «${NBSP}J'ai pris connaissance des contrôles à examiner${NBSP}» pour publier.`;

/** Raison de repli si l'API n'en donne pas pour une publication qui n'est pas un brouillon. */
const MESSAGE_PAS_BROUILLON = "Seul un brouillon peut être publié.";

/**
 * Miroir, côté interface, de la règle de l'API (`publiable`, `motif_non_publiable`, `acquittement_requis`) :
 * sert seulement à désactiver le bouton « Publier » avec une raison. Le serveur reste juge : ses refus
 * (409, 422) sont affichés tels quels.
 */
export function peutPublier(detail: PublicationDetail, acquitte: boolean): { possible: boolean; raison: string | null } {
  if (detail.publication.statut !== "brouillon") {
    return { possible: false, raison: detail.motif_non_publiable ?? MESSAGE_PAS_BROUILLON };
  }
  if (!detail.publiable) {
    return { possible: false, raison: detail.motif_non_publiable ?? "Publication impossible pour le moment." };
  }
  if (detail.acquittement_requis && !acquitte) {
    return { possible: false, raison: MESSAGE_ACQUITTEMENT };
  }
  return { possible: true, raison: null };
}

/** Message d'une erreur du serveur (5xx), dont le corps n'est pas un message destiné à l'administrateur. */
export const MESSAGE_SERVEUR = `Erreur du serveur${NBSP}: l'opération n'a pas abouti. Réessayez dans un instant${NBSP}; si l'erreur persiste, consultez les journaux de l'API.`;

/** Message d'une réponse d'erreur : celui de l'API tel quel (409, 413, 422...), un message générique pour 5xx. */
export function messageReponse(statut: number, erreur: unknown): string {
  return statut >= 500 ? MESSAGE_SERVEUR : messageApi(erreur);
}
