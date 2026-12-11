"use client";

import { Dialog } from "@base-ui/react/dialog";
import { LoaderCircle } from "lucide-react";
import { useState } from "react";
import { piegerTabulation } from "@/components/compte/DialogueSuppression";

/**
 * Confirmation d'une action sensible (désactiver, retirer le rôle, supprimer) : texte explicite, focus piégé
 * dans la boîte, Échap pour fermer. Le focus initial est sur « Annuler » (premier élément). `onConfirmer`
 * renvoie un message d'erreur de l'API, ou rien si l'action a réussi (la boîte se ferme).
 */
export function DialogueConfirmation({
  open,
  titre,
  description,
  libelleConfirmer,
  onOpenChange,
  finalFocus,
  onConfirmer,
}: {
  open: boolean;
  titre: string;
  description: string;
  libelleConfirmer: string;
  onOpenChange: (ouvert: boolean) => void;
  /** Élément qui reçoit le focus à la fermeture (`true` : comportement par défaut, retour au déclencheur). */
  finalFocus?: () => HTMLElement | boolean | null;
  onConfirmer: () => Promise<string | undefined> | string | undefined | void;
}) {
  const [enCours, setEnCours] = useState(false);
  const [erreur, setErreur] = useState<string>();

  function fermer(o: boolean) {
    if (enCours) return;
    if (!o) setErreur(undefined);
    onOpenChange(o);
  }

  async function confirmer() {
    setErreur(undefined);
    setEnCours(true);
    const e = await onConfirmer();
    setEnCours(false);
    if (e) setErreur(e);
    else fermer(false);
  }

  return (
    <Dialog.Root open={open} onOpenChange={fermer}>
      <Dialog.Portal>
        <Dialog.Backdrop className="fixed inset-0 z-40 bg-black/50" />
        <Dialog.Popup
          finalFocus={finalFocus}
          onKeyDown={piegerTabulation}
          className="fixed top-1/2 left-1/2 z-50 max-h-[calc(100dvh-2rem)] w-[calc(100vw-2rem)] max-w-md -translate-x-1/2 -translate-y-1/2 space-y-4 overflow-y-auto rounded-lg border border-bordure bg-fond p-6 text-texte shadow-xl"
        >
          <Dialog.Title className="text-xl font-bold">{titre}</Dialog.Title>
          <Dialog.Description className="text-base leading-7">{description}</Dialog.Description>
          {erreur ? (
            <p role="alert" className="rounded-lg border border-donnee-alerte px-3 py-2 text-sm">
              {erreur}
            </p>
          ) : null}
          <div className="flex flex-wrap justify-end gap-3">
            <Dialog.Close
              disabled={enCours}
              className="inline-flex h-11 items-center rounded-lg border border-bordure-forte bg-fond px-5 text-base font-bold hover:bg-surface focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-marque"
            >
              Annuler
            </Dialog.Close>
            <button
              type="button"
              onClick={() => void confirmer()}
              disabled={enCours}
              aria-busy={enCours}
              className="inline-flex h-11 items-center gap-2 rounded-lg bg-marque px-5 text-base font-bold text-primary-foreground hover:opacity-90 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-marque disabled:opacity-60"
            >
              {enCours ? <LoaderCircle aria-hidden="true" className="size-4 animate-spin" /> : null}
              {libelleConfirmer}
            </button>
          </div>
        </Dialog.Popup>
      </Dialog.Portal>
    </Dialog.Root>
  );
}
