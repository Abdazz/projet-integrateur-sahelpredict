import createClient, { type Middleware } from "openapi-fetch";
import { cookies, headers } from "next/headers";
import { redirect } from "next/navigation";
import { cheminDeConnexion } from "@/lib/acces";
import type { paths } from "./types";

const ORIGINE_WEB = process.env.SAHELPREDICT_ORIGINE_WEB ?? "http://localhost:3000";

function urlApiInterne(): string {
  return process.env.SAHELPREDICT_API_INTERNE ?? "http://localhost:8000";
}

/**
 * Client pour les composants serveur : appelle l'API directement, reprend le
 * cookie de la requête entrante et, pour les requêtes qui modifient l'état,
 * envoie l'en-tête `Origin` exigé par l'API. Une réponse 401 redirige vers
 * `/connexion?suite=<chemin>` (sauf si `redirigerSi401` est faux).
 */
export async function apiServeur({
  redirigerSi401 = true,
}: { redirigerSi401?: boolean } = {}) {
  const [temoins, entetes] = await Promise.all([cookies(), headers()]);
  const cookie = temoins.toString();
  const chemin = entetes.get("x-chemin") ?? "/";

  const intergiciel: Middleware = {
    onRequest({ request }) {
      if (cookie) request.headers.set("cookie", cookie);
      if (request.method !== "GET" && request.method !== "HEAD") {
        request.headers.set("origin", ORIGINE_WEB);
      }
      return request;
    },
    onResponse({ response }) {
      if (response.status === 401 && redirigerSi401) {
        redirect(cheminDeConnexion(chemin));
      }
      return response;
    },
  };

  const client = createClient<paths>({ baseUrl: urlApiInterne() });
  client.use(intergiciel);
  return client;
}
