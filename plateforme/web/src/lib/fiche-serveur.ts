import { cache } from "react";
import { apiServeur, siIndisponible } from "@/lib/api/serveur";
import type { components } from "@/lib/api/types";

export type ReponseFiche =
  | { statut: "ok"; fiche: components["schemas"]["FicheMarche"] }
  | { statut: "marche_inconnu" }
  | { statut: "reunion_inconnue" }
  | { statut: "indisponible" };

/**
 * Fiche d'un marché pour une réunion, dédupliquée pour une requête (page et `generateMetadata`).
 * `statut` : « ok », « marche_inconnu » (404 sur le marché), « reunion_inconnue » (404 sur la réunion),
 * « indisponible » (échec d'appel ou autre erreur).
 */
export const chargerFiche = cache(async (marketId: number, moisReunion: string): Promise<ReponseFiche> => {
  const api = await apiServeur();
  const r = await api
    .GET("/api/v1/marches/{market_id}", { params: { path: { market_id: marketId }, query: { mois_reunion: moisReunion } } })
    .catch(siIndisponible);
  if (!r) return { statut: "indisponible" };
  if (r.data) return { statut: "ok", fiche: r.data };
  if (r.response.status === 404) {
    const detail = (r.error as { detail?: unknown } | undefined)?.detail;
    // Seul « Marché inconnu ou non couvert » parle du marché ; l'autre 404 parle de la réunion.
    return typeof detail === "string" && /^Aucune publication/.test(detail) ? { statut: "reunion_inconnue" } : { statut: "marche_inconnu" };
  }
  return { statut: "indisponible" };
});
