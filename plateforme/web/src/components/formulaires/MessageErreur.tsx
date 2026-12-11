import { CircleAlert, CircleCheck } from "lucide-react";
import type { ReactNode } from "react";

/**
 * Zone d'erreur du formulaire (réponse de l'API, réseau). `role="alert"` : annoncée dès son
 * apparition. Le texte reste lisible sans la couleur : icône et texte la portent aussi.
 */
export function MessageErreur({ children, id }: { children?: ReactNode; id?: string }) {
  if (!children) return null;
  return (
    <div
      role="alert"
      id={id}
      className="flex items-start gap-3 rounded-lg border border-donnee-alerte bg-fond px-4 py-3 text-sm text-texte"
    >
      <CircleAlert aria-hidden="true" className="mt-0.5 size-5 shrink-0 text-donnee-alerte" />
      <p>{children}</p>
    </div>
  );
}

/** Confirmation (réponses 202 et 204 de l'API), annoncée poliment. */
export function MessageConfirmation({
  titre,
  children,
}: {
  titre: string;
  children?: ReactNode;
}) {
  return (
    <div
      role="status"
      className="flex items-start gap-3 rounded-lg border border-marque bg-surface px-4 py-4 text-sm text-texte"
    >
      <CircleCheck aria-hidden="true" className="mt-0.5 size-5 shrink-0 text-marque" />
      <div className="space-y-2">
        <p className="text-base font-bold">{titre}</p>
        {children}
      </div>
    </div>
  );
}
