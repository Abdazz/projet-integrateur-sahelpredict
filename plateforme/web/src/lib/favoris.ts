import { apiClient } from "@/lib/api/client";
import { MESSAGE_RESEAU } from "@/lib/api/erreurs";
import { messageReponse } from "@/lib/api/messages";
import type { components } from "@/lib/api/types";

type Ligne = components["schemas"]["LignePrevision"];

/**
 * Suit (`PUT`) ou ne suit plus (`DELETE`) un marché pour les trois céréales. Les deux appels sont idempotents.
 * Renvoie `null` en cas de succès, sinon le message à afficher : celui de l'API (« Marché inconnu »...), un message
 * générique pour une erreur du serveur, ou le message réseau.
 */
export async function changerSuivi(marketId: number, suivre: boolean): Promise<string | null> {
  const chemin = { params: { path: { market_id: marketId } } };
  try {
    const { response, error } = suivre
      ? await apiClient.PUT("/api/v1/favoris/{market_id}", chemin)
      : await apiClient.DELETE("/api/v1/favoris/{market_id}", chemin);
    return response.ok ? null : messageReponse(response.status, error);
  } catch {
    return MESSAGE_RESEAU;
  }
}

/** Identifiants des marchés suivis (réponse de `GET /favoris`). */
export function idsSuivis(favoris: readonly { market_id: number }[]): Set<number> {
  return new Set(favoris.map((f) => f.market_id));
}

/** Nombre de lignes (marché, céréale) en risque de hausse sur les marchés suivis. */
export function compterRisquesSuivis(lignes: readonly Ligne[], suivis: ReadonlySet<number>): number {
  return lignes.filter((l) => l.alerte && suivis.has(l.market_id)).length;
}

/** « 2 risques de hausse sur vos 3 marchés suivis », « Aucun risque de hausse sur votre marché suivi ». */
export function phraseRisquesSuivis(risques: number, marches: number): string {
  const debut = risques === 0 ? "Aucun risque de hausse" : `${risques} ${risques === 1 ? "risque" : "risques"} de hausse`;
  const fin = marches === 1 ? "sur votre marché suivi" : `sur vos ${marches} marchés suivis`;
  return `${debut} ${fin}`;
}
