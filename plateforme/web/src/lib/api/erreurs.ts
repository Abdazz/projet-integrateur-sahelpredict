/** Message affiché quand l'API ne répond pas (réseau coupé, serveur arrêté). */
export const MESSAGE_RESEAU =
  "Connexion impossible pour le moment. Vérifiez votre connexion Internet, puis réessayez.";

/** Message affiché pour une réponse 422 : les champs sont déjà contrôlés dans le formulaire. */
export const MESSAGE_DONNEES_INVALIDES =
  "Certaines informations ne sont pas valides. Vérifiez le formulaire, puis réessayez.";

/**
 * Message à afficher pour une réponse d'erreur de l'API : le texte français de `detail`
 * tel quel ; une erreur de validation (liste) devient un message générique.
 */
export function messageDErreur(erreur: unknown): string {
  const detail = (erreur as { detail?: unknown } | null | undefined)?.detail;
  if (typeof detail === "string" && detail.trim() !== "") return detail;
  return MESSAGE_DONNEES_INVALIDES;
}
