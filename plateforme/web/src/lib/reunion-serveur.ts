import { cache } from "react";
import { apiServeur } from "@/lib/api/serveur";
import type { components } from "@/lib/api/types";
import { formatMois } from "@/lib/format";
import { moisParDefaut, reunionValide } from "@/lib/reunion";

type Reunion = components["schemas"]["Reunion"];

export type ResultatReunion =
  | { statut: "message"; titre: string; texte: string; lien?: { href: string; libelle: string } }
  | { statut: "ok"; data: Reunion; demande: string | null; api: Awaited<ReturnType<typeof apiServeur>> };

/**
 * Résout `?reunion=` pour une page serveur : même comportement partout (accueil, carte).
 * `chemin` : page de retour proposée dans les messages (la réunion par défaut de cette page).
 */
export async function chargerReunion(
  brut: string | string[] | undefined,
  chemin = "/",
): Promise<ResultatReunion> {
  const demande = Array.isArray(brut) ? brut[0] : brut;
  const api = await apiServeur();

  const liste = await api
    .GET("/api/v1/reunions")
    .then((r) => r.data)
    .catch(() => undefined);
  if (!liste) {
    return {
      statut: "message",
      titre: "Service momentanément indisponible",
      texte: "Service momentanément indisponible, réessayez.",
    };
  }
  const parDefaut = moisParDefaut(
    liste.map((r) => r.mois_reunion),
    new Date(),
  );
  if (parDefaut === null) {
    return {
      statut: "message",
      titre: "Aucune réunion publiée",
      texte: "Aucune prévision n'a encore été publiée. Revenez après la prochaine publication des prix.",
    };
  }

  const retour = { href: chemin, libelle: `Revenir à la réunion de ${formatMois(parDefaut)}` };

  if (demande !== undefined && !reunionValide(demande)) {
    return {
      statut: "message",
      titre: "Réunion introuvable",
      texte:
        "Le mois demandé n'est pas valide : indiquez-le sous la forme AAAA-MM, ou choisissez une réunion dans la liste de l'en-tête.",
      lien: retour,
    };
  }

  const reunion = demande ?? parDefaut;
  const resultat = await api
    .GET("/api/v1/reunions/{mois_reunion}", { params: { path: { mois_reunion: reunion } } })
    .catch(() => null);
  if (!resultat?.data) {
    const absente = resultat?.response.status === 404;
    return {
      statut: "message",
      titre: "Réunion introuvable",
      texte: absente
        ? `Aucune prévision n'a été publiée pour la réunion de ${formatMois(reunion)}. Choisissez une autre réunion dans la liste de l'en-tête.`
        : "Service momentanément indisponible, réessayez.",
      lien: retour,
    };
  }
  return { statut: "ok", data: resultat.data, demande: demande ?? null, api };
}

/**
 * Même résolution, dédupliquée pour une requête : `generateMetadata` et la page d'une même route
 * partagent le résultat (un seul jeu d'appels à l'API).
 */
export const chargerReunionPartagee = cache((demande: string | undefined, chemin: string) =>
  chargerReunion(demande, chemin),
);
