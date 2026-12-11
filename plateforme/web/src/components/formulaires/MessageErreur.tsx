"use client";

import { CircleAlert, CircleCheck } from "lucide-react";
import { useEffect, useState, type ReactNode } from "react";

/**
 * Zone d'erreur du formulaire (réponse de l'API, réseau). `role="alert"` : annoncée dès son
 * apparition. Le texte reste lisible sans la couleur : icône et texte la portent aussi.
 */
export function MessageErreur({ children }: { children?: ReactNode }) {
  if (!children) return null;
  return (
    <div
      role="alert"
      className="flex items-start gap-3 rounded-lg border border-donnee-alerte bg-fond px-4 py-3 text-sm text-texte"
    >
      <CircleAlert aria-hidden="true" className="mt-0.5 size-5 shrink-0 text-donnee-alerte" />
      <p>{children}</p>
    </div>
  );
}

/**
 * Confirmation (réponses 202, 204 et 200 de l'API), annoncée poliment. La zone `role="status"` est montée vide puis
 * remplie après le premier rendu : une région déjà remplie à son apparition n'est pas annoncée par les lecteurs d'écran.
 */
export function MessageConfirmation({
  titre,
  children,
}: {
  titre: string;
  children?: ReactNode;
}) {
  const [remplie, setRemplie] = useState(false);
  // Remplissage différé voulu (région vivante) : un état dérivé du rendu ne convient pas ici.
  // eslint-disable-next-line react-hooks/set-state-in-effect
  useEffect(() => setRemplie(true), []);
  return (
    <div
      role="status"
      className="flex items-start gap-3 rounded-lg border border-marque bg-surface px-4 py-4 text-sm text-texte"
    >
      {remplie ? (
        <>
          <CircleCheck aria-hidden="true" className="mt-0.5 size-5 shrink-0 text-marque" />
          <div className="space-y-2">
            <p className="text-base font-bold">{titre}</p>
            {children}
          </div>
        </>
      ) : null}
    </div>
  );
}
