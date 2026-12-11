/** Pages accessibles sans session. Toute autre page exige le cookie `sp_session`. */
export const CHEMINS_PUBLICS = [
  "/connexion",
  "/demande-acces",
  "/mot-de-passe-oublie",
  "/reinitialiser",
  // Lien de désabonnement reçu par courriel : ouvert sans session (rien ne change sans clic sur le bouton).
  "/desabonnement",
  // Pages légales : lisibles avant de demander un accès (le formulaire collecte des données personnelles).
  "/mentions-legales",
  "/confidentialite",
] as const;

export const COOKIE_SESSION = "sp_session";

export function estCheminPublic(chemin: string): boolean {
  return CHEMINS_PUBLICS.some(
    (p) => chemin === p || chemin.startsWith(`${p}/`),
  );
}

/** Adresse de la page de connexion, avec la page demandée dans `suite` (sauf la racine). */
export function cheminDeConnexion(cheminDemande: string): string {
  if (cheminDemande === "/" || cheminDemande === "") return "/connexion";
  return `/connexion?suite=${encodeURIComponent(cheminDemande)}`;
}

/**
 * Page d'arrivée après connexion. N'accepte qu'un chemin interne : une seule « / » initiale,
 * ni « // » ni « /\ » (interprétés comme une adresse externe par les navigateurs), aucun
 * caractère de contrôle (les tabulations et sauts de ligne sont ignorés par l'analyseur d'URL).
 * Toute autre valeur ramène à la racine.
 */
export function suiteSure(valeur: string | string[] | null | undefined): string {
  if (typeof valeur !== "string") return "/";
  if (!valeur.startsWith("/")) return "/";
  if (valeur.startsWith("//") || valeur.startsWith("/\\")) return "/";
  if (/[\u0000-\u001f\u007f]/.test(valeur)) return "/";
  try {
    if (new URL(valeur, "http://sahelpredict.invalid").origin !== "http://sahelpredict.invalid") return "/";
  } catch {
    return "/";
  }
  return valeur;
}
