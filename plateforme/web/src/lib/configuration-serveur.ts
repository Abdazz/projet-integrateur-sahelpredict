import { apiServeur } from "@/lib/api/serveur";
import type { components } from "@/lib/api/types";

export type Configuration = components["schemas"]["ConfigurationSortie"];

/**
 * État public de la plateforme (`GET /api/v1/configuration`, sans session) : demande d'accès ouverte ou
 * fermée, courriels en service ou non. Les messages affichés viennent de l'API. Une panne de l'API ou une
 * réponse inattendue lève une erreur : la page ne doit pas deviner un état (ni montrer un formulaire
 * qui ne peut pas aboutir, ni annoncer à tort que les courriels sont coupés).
 */
export async function lireConfiguration(): Promise<Configuration> {
  const api = await apiServeur({ redirigerSi401: false });
  const r = await api.GET("/api/v1/configuration");
  if (!r.response.ok || !r.data) {
    throw new Error(`Configuration indisponible (HTTP ${r.response.status}).`);
  }
  return r.data;
}
