import { cache } from "react";
import { apiServeur, siIndisponible } from "@/lib/api/serveur";
import type { components } from "@/lib/api/types";

type Compte = components["schemas"]["CompteSortie"];

/**
 * Compte connecté, dédupliqué pour une requête (le layout des pages légales et la coquille de l'application
 * partagent un seul GET /moi). `null` si pas de session ou API injoignable ; ne redirige jamais.
 */
export const chargerMoi = cache(async (): Promise<Compte | null> => {
  const api = await apiServeur({ redirigerSi401: false });
  const r = await api.GET("/api/v1/moi").catch(siIndisponible);
  return r?.response.ok ? (r.data ?? null) : null;
});
