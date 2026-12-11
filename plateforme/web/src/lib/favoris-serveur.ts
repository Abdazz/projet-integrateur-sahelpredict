import { cache } from "react";
import { apiServeur, siIndisponible } from "@/lib/api/serveur";
import type { components } from "@/lib/api/types";

type Favori = components["schemas"]["FavoriSortie"];

/**
 * Marchés suivis du compte connecté (`GET /favoris`), dédupliqués pour une requête. `null` si l'API ne répond pas
 * ou refuse : la page masque alors ce qui en dépend plutôt que d'afficher un état faux (« aucun marché suivi »).
 */
export const chargerFavoris = cache(async (): Promise<Favori[] | null> => {
  const api = await apiServeur();
  const r = await api.GET("/api/v1/favoris").catch(siIndisponible);
  return r?.response.ok ? (r.data ?? null) : null;
});
