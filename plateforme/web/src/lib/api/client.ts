import createClient from "openapi-fetch";
import type { paths } from "./types";

/**
 * Client navigateur. `baseUrl` vide : les appels passent par le relais Next
 * (`/api/:chemin*` vers l'API), ce qui garde l'origine http://localhost:3000
 * exigée par l'API pour les requêtes qui modifient l'état.
 */
export const apiClient = createClient<paths>({
  baseUrl: "",
  credentials: "include",
});
