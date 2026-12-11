/** Pages accessibles sans session. Toute autre page exige le cookie `sp_session`. */
export const CHEMINS_PUBLICS = [
  "/connexion",
  "/demande-acces",
  "/mot-de-passe-oublie",
  "/reinitialiser",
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
