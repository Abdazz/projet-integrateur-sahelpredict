"use client";

import { Dialog } from "@base-ui/react/dialog";
import { LoaderCircle } from "lucide-react";
import { useState, type KeyboardEvent } from "react";
import { apiClient } from "@/lib/api/client";
import { MESSAGE_RESEAU } from "@/lib/api/erreurs";
import { messageApi } from "@/lib/api/messages";

/** Garde la tabulation à l'intérieur de la boîte : Tab après le dernier élément revient au premier, et inversement. */
export function piegerTabulation(e: KeyboardEvent<HTMLElement>) {
  if (e.key !== "Tab") return;
  const focalisables = [...e.currentTarget.querySelectorAll<HTMLElement>("button:not([disabled]), [href], input, textarea, select, [tabindex]:not([tabindex='-1'])")];
  if (focalisables.length === 0) return;
  const premier = focalisables[0];
  const dernier = focalisables[focalisables.length - 1];
  const actif = document.activeElement;
  if (e.shiftKey && actif === premier) {
    e.preventDefault();
    dernier.focus();
  } else if (!e.shiftKey && actif === dernier) {
    e.preventDefault();
    premier.focus();
  }
}

/**
 * Confirmation de la demande de suppression dans une boîte de dialogue de l'interface (piège du focus,
 * Échap pour fermer, titre et description reliés). Le focus initial est sur « Annuler » : l'action
 * destructrice n'est jamais celle du focus par défaut.
 */
export function DialogueSuppression({
  open,
  onOpenChange,
  onConfirmee,
}: {
  open: boolean;
  onOpenChange: (ouvert: boolean) => void;
  onConfirmee: () => void;
}) {
  const [enCours, setEnCours] = useState(false);
  const [erreur, setErreur] = useState<string>();

  async function confirmer() {
    setEnCours(true);
    setErreur(undefined);
    try {
      const { response, error } = await apiClient.POST("/api/v1/moi/demande-suppression");
      if (response.ok) {
        onConfirmee();
        onOpenChange(false);
      } else {
        setErreur(messageApi(error));
      }
    } catch {
      setErreur(MESSAGE_RESEAU);
    }
    setEnCours(false);
  }

  return (
    <Dialog.Root
      open={open}
      onOpenChange={(o) => {
        if (enCours) return;
        if (!o) setErreur(undefined);
        onOpenChange(o);
      }}
    >
      <Dialog.Portal>
        <Dialog.Backdrop className="fixed inset-0 z-40 bg-black/50" />
        <Dialog.Popup
          onKeyDown={piegerTabulation}
          className="fixed top-1/2 left-1/2 z-50 w-[calc(100vw-2rem)] max-w-md -translate-x-1/2 -translate-y-1/2 space-y-4 rounded-lg border border-bordure bg-fond p-6 text-texte shadow-xl"
        >
          <Dialog.Title className="text-xl font-bold">Demander la suppression de votre compte&nbsp;?</Dialog.Title>
          <Dialog.Description className="text-base leading-7">
            Un administrateur supprimera votre compte et vos données personnelles. Cette demande n&apos;est pas
            immédiate et ne vous déconnecte pas.
          </Dialog.Description>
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
              Demander la suppression
            </button>
          </div>
        </Dialog.Popup>
      </Dialog.Portal>
    </Dialog.Root>
  );
}
