import { notFound } from "next/navigation";
import type { components } from "@/lib/api/types";
import { chargerMoi } from "@/lib/moi-serveur";

type Compte = components["schemas"]["CompteSortie"];

/**
 * Garde de l'espace d'administration, côté serveur : renvoie le compte connecté s'il est administrateur,
 * sinon appelle `notFound()` (404 et non 403, pour ne pas révéler l'existence de l'espace).
 * À appeler dans la mise en page de `/admin` ET dans chaque page : une mise en page n'est pas rejouée à
 * chaque navigation côté client. Aucun `loading.tsx` sous `/admin` : le statut 404 doit partir avant le flux.
 * `chargerMoi` est dédupliqué pour une requête : la coquille, la mise en page et la page partagent un seul GET /moi.
 * `chargerMoi` renvoie `null` aussi bien sans session que lorsque l'API ne répond pas à GET /moi : une panne de
 * l'API donne donc aussi un 404 sur `/admin` (accepté : le brief demande `notFound()` dès qu'il n'y a pas de compte).
 */
export async function exigerAdministrateur(): Promise<Compte> {
  const moi = await chargerMoi();
  if (!moi || moi.role !== "administrateur") notFound();
  return moi;
}
