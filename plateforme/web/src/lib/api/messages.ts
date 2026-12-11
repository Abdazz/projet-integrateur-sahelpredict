import { messageDErreur } from "./erreurs";

/**
 * Message d'une réponse d'erreur de l'API. Pour une erreur de validation (422, `detail` en liste),
 * reprend le premier message de l'API (sans le préfixe technique « Value error, ») plutôt qu'un texte générique.
 */
export function messageApi(erreur: unknown): string {
  const detail = (erreur as { detail?: unknown } | null | undefined)?.detail;
  if (Array.isArray(detail)) {
    const msg = (detail[0] as { msg?: unknown } | undefined)?.msg;
    if (typeof msg === "string" && msg.trim() !== "") {
      const net = msg.replace(/^Value error,\s*/i, "").trim();
      const phrase = net.charAt(0).toUpperCase() + net.slice(1);
      return /[.!?]$/.test(phrase) ? phrase : `${phrase}.`;
    }
  }
  return messageDErreur(erreur);
}

/** Message d'une erreur du serveur (5xx) : son corps n'est pas un message destiné à l'utilisateur. */
export const MESSAGE_SERVEUR = "Erreur du serveur\u00a0: l'opération n'a pas abouti. Réessayez dans un instant.";

/**
 * Message d'une réponse d'erreur selon son statut : message générique pour une erreur du serveur (5xx), sinon celui de
 * l'API tel quel (`messageApi` : 409, 413, 422...).
 */
export function messageReponse(statut: number, erreur: unknown): string {
  return statut >= 500 ? MESSAGE_SERVEUR : messageApi(erreur);
}
