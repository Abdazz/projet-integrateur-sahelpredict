import createClient, { type Middleware } from "openapi-fetch";
import { cookies, headers } from "next/headers";
import { redirect, unstable_rethrow } from "next/navigation";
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
 * `/connexion?suite=<chemin>` (sauf si `redirigerSi401` est faux) : la redirection est une
 * erreur de contrôle de Next, levée par l'appel ; ne jamais l'avaler (voir `siIndisponible`).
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

/**
 * À passer à `.catch` des appels de `apiServeur` : une panne réseau devient `null` (la page affiche
 * « Service momentanément indisponible »), mais les erreurs de contrôle de Next (redirection vers
 * /connexion sur 401, notFound...) sont relancées, jamais avalées.
 */
export function siIndisponible(erreur: unknown): null {
  unstable_rethrow(erreur);
  return null;
}
