"use client";

import { Dialog } from "@base-ui/react/dialog";
import { LoaderCircle } from "lucide-react";
import { useId, useState } from "react";
import { piegerTabulation } from "@/components/compte/DialogueSuppression";

export const LONGUEUR_MAX_MOTIF = 500;

/**
 * Refus d'une demande d'accès : motif obligatoire (500 caractères au plus, compteur visible), conservé et
 * envoyé à la personne. `onEnvoyer` renvoie un message d'erreur, ou rien si l'envoi a réussi (la boîte se ferme).
 */
export function DialogueRefus({
  open,
  nom,
  onOpenChange,
  finalFocus,
  onEnvoyer,
}: {
  open: boolean;
  nom: string;
  onOpenChange: (ouvert: boolean) => void;
  /** Élément qui reçoit le focus à la fermeture (`true` : comportement par défaut, retour au déclencheur). */
  finalFocus?: () => HTMLElement | boolean | null;
  onEnvoyer: (motif: string) => Promise<string | undefined> | string | undefined | void;
}) {
  const [motif, setMotif] = useState("");
  const [erreurChamp, setErreurChamp] = useState<string>();
  const [erreurApi, setErreurApi] = useState<string>();
  const [enCours, setEnCours] = useState(false);
  const idChamp = useId();
  const idAide = `${idChamp}-aide`;
  const idErreur = `${idChamp}-erreur`;

  function fermer(o: boolean) {
    if (enCours) return;
    if (!o) {
      setMotif("");
      setErreurChamp(undefined);
      setErreurApi(undefined);
    }
    onOpenChange(o);
  }

  async function envoyer() {
    const propre = motif.trim();
    setErreurApi(undefined);
    if (propre === "") {
      setErreurChamp("Indiquez le motif du refus.");
      document.getElementById(idChamp)?.focus();
      return;
    }
    setErreurChamp(undefined);
    setEnCours(true);
    const erreur = await onEnvoyer(propre);
    setEnCours(false);
    if (erreur) setErreurApi(erreur);
    else fermer(false);
  }

  return (
    <Dialog.Root open={open} onOpenChange={fermer}>
      <Dialog.Portal>
        <Dialog.Backdrop className="fixed inset-0 z-40 bg-black/50" />
        <Dialog.Popup
          finalFocus={finalFocus}
          onKeyDown={piegerTabulation}
          className="fixed top-1/2 left-1/2 z-50 max-h-[calc(100dvh-2rem)] w-[calc(100vw-2rem)] max-w-lg -translate-x-1/2 -translate-y-1/2 space-y-4 overflow-y-auto rounded-lg border border-bordure bg-fond p-6 text-texte shadow-xl"
        >
          <Dialog.Title className="text-xl font-bold">Refuser la demande de {nom}&nbsp;?</Dialog.Title>
          <Dialog.Description className="text-base leading-7">
            Le motif est conservé et envoyé à la personne par courriel. Il doit lui permettre de comprendre la décision.
          </Dialog.Description>
          <div className="space-y-1.5">
            <label htmlFor={idChamp} className="block text-base font-bold">
              Motif du refus (obligatoire)
            </label>
            <textarea
              id={idChamp}
              value={motif}
              onChange={(e) => setMotif(e.target.value)}
              maxLength={LONGUEUR_MAX_MOTIF}
              rows={5}
              required
              aria-required="true"
              aria-invalid={erreurChamp ? "true" : undefined}
              aria-describedby={erreurChamp ? `${idAide} ${idErreur}` : idAide}
              className="block w-full rounded-lg border border-bordure-forte bg-fond px-3 py-2 text-base leading-7 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-marque"
            />
            <p id={idAide} className="text-right text-sm text-texte-doux tabular-nums">
              {motif.length}&nbsp;/&nbsp;{LONGUEUR_MAX_MOTIF}&nbsp;caractères
            </p>
            {erreurChamp ? (
              <p id={idErreur} role="alert" className="text-sm font-bold text-texte">
                {erreurChamp}
              </p>
            ) : null}
          </div>
          {erreurApi ? (
            <p role="alert" className="rounded-lg border border-donnee-alerte px-3 py-2 text-sm">
              {erreurApi}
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
              onClick={() => void envoyer()}
              disabled={enCours}
              aria-busy={enCours}
              className="inline-flex h-11 items-center gap-2 rounded-lg bg-marque px-5 text-base font-bold text-primary-foreground hover:opacity-90 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-marque disabled:opacity-60"
            >
              {enCours ? <LoaderCircle aria-hidden="true" className="size-4 animate-spin" /> : null}
              Refuser la demande
            </button>
          </div>
        </Dialog.Popup>
      </Dialog.Portal>
    </Dialog.Root>
  );
}
