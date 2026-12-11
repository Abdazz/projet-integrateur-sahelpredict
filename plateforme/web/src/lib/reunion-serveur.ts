import { cache } from "react";
import { apiServeur, siIndisponible } from "@/lib/api/serveur";
import type { components } from "@/lib/api/types";
import { formatMois } from "@/lib/format";
import { moisCourant, moisParDefaut, reunionValide } from "@/lib/reunion";

type Reunion = components["schemas"]["Reunion"];

export type ResultatReunion =
  | { statut: "message"; titre: string; texte: string; lien?: { href: string; libelle: string } }
  | { statut: "ok"; data: Reunion; demande: string | null; api: Awaited<ReturnType<typeof apiServeur>> };

/** `GET /reunions` dédupliqué pour une requête (coquille et page) ; `null` si l'API ne répond pas. */
export const listerReunions = cache(async () => {
  const api = await apiServeur();
  return api
    .GET("/api/v1/reunions")
    .then((r) => r.data ?? null)
    .catch(siIndisponible);
});

/** `GET /reunions/{mois}` dédupliqué pour une requête ; `null` si l'API ne répond pas. */
export const lireReunion = cache(async (mois: string) => {
  const api = await apiServeur();
  return api.GET("/api/v1/reunions/{mois_reunion}", { params: { path: { mois_reunion: mois } } }).catch(siIndisponible);
});

export type ReunionParDefaut = {
  /** Réunions publiées, de la plus récente à la plus ancienne ; `null` si l'API ne répond pas. */
  publiees: string[] | null;
  /** Mois courant s'il est servi par l'API (publié ou « données trop anciennes »), sinon `null`. */
  courant: string | null;
  /** Réunion affichée sans paramètre. */
  parDefaut: string | null;
};

/**
 * Réunion par défaut : le mois courant dès que l'API répond 200 pour lui (y compris l'état
 * « données trop anciennes »), sinon la plus récente publiée (404 sur le mois courant).
 */
export const reunionParDefaut = cache(async (): Promise<ReunionParDefaut> => {
  const maintenant = new Date();
  const courant = moisCourant(maintenant);
  const [liste, reponse] = await Promise.all([listerReunions(), lireReunion(courant)]);
  const publiees = liste ? liste.map((r) => r.mois_reunion) : null;
  const disponible = Boolean(reponse?.data);
  return {
    publiees,
    courant: disponible ? courant : null,
    parDefaut: publiees === null && !disponible ? null : moisParDefaut(publiees ?? [], maintenant, disponible),
  };
});

/**
 * Résout `?reunion=` pour une page serveur : même comportement partout (accueil, carte, liste...).
 * `chemin` : page de retour proposée dans les messages (la réunion par défaut de cette page).
 */
export async function chargerReunion(
  brut: string | string[] | undefined,
  chemin = "/",
): Promise<ResultatReunion> {
  const demande = Array.isArray(brut) ? brut[0] : brut;
  const api = await apiServeur();
  const { publiees, parDefaut } = await reunionParDefaut();

  if (publiees === null) {
    return {
      statut: "message",
      titre: "Service momentanément indisponible",
      texte: "Service momentanément indisponible, réessayez.",
    };
  }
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
  const resultat = await lireReunion(reunion);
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
