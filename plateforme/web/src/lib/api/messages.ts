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
