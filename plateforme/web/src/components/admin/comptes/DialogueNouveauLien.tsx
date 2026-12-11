"use client";

import { Dialog } from "@base-ui/react/dialog";
import { LoaderCircle } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { piegerTabulation } from "@/components/compte/DialogueSuppression";
import { creerLien, type CompteAdmin, type LienAcces } from "@/lib/admin/comptes";
import { PanneauLien } from "./PanneauLien";

const BOUTON =
  "inline-flex h-11 items-center gap-2 rounded-lg px-5 text-base font-bold focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-marque disabled:opacity-60";
const BOUTON_PRINCIPAL = `${BOUTON} bg-marque text-primary-foreground hover:opacity-90`;
const BOUTON_SECONDAIRE = `${BOUTON} border border-bordure-forte bg-fond hover:bg-surface`;

/**
 * « Nouveau lien d'accès » pour un compte actif : confirmation (le lien précédent cessera de fonctionner), puis le
 * nouveau lien, affiché une seule fois dans la même boîte. Le focus initial est sur « Annuler » ; une erreur de l'API
 * s'affiche dans la boîte (role="alert").
 */
export function DialogueNouveauLien({
  open,
  compte,
  onOpenChange,
}: {
  open: boolean;
  compte: CompteAdmin | null;
  onOpenChange: (ouvert: boolean) => void;
}) {
  const [enCours, setEnCours] = useState(false);
  const [erreur, setErreur] = useState<string>();
  const [resultat, setResultat] = useState<LienAcces | null>(null);
  const boutonCopier = useRef<HTMLButtonElement>(null);
  const nom = compte?.nom ?? "";

  useEffect(() => {
    if (resultat) boutonCopier.current?.focus();
  }, [resultat]);

  function fermer(o: boolean) {
    if (enCours) return;
    if (!o) {
      // Le lien n'est conservé nulle part : fermer la boîte le perd.
      setErreur(undefined);
      setResultat(null);
    }
    onOpenChange(o);
  }

  async function confirmer() {
    if (!compte) return;
    setErreur(undefined);
    setEnCours(true);
    const r = await creerLien(compte.id);
    setEnCours(false);
    if (r.ok) setResultat(r.lien);
    else setErreur(r.message);
  }

  return (
    <Dialog.Root open={open} onOpenChange={fermer}>
      <Dialog.Portal>
        <Dialog.Backdrop className="fixed inset-0 z-40 bg-black/50" />
        <Dialog.Popup
          onKeyDown={piegerTabulation}
          className="fixed top-1/2 left-1/2 z-50 max-h-[calc(100dvh-2rem)] w-[calc(100vw-2rem)] max-w-lg -translate-x-1/2 -translate-y-1/2 space-y-4 overflow-y-auto rounded-lg border border-bordure bg-fond p-6 text-texte shadow-xl"
        >
          {resultat ? (
            <>
              <Dialog.Title className="text-xl font-bold break-words">Nouveau lien d&apos;accès pour {nom}</Dialog.Title>
              <Dialog.Description className="text-base leading-7">
                Les liens précédents de {nom} ne fonctionnent plus.
              </Dialog.Description>
              <PanneauLien resultat={resultat} refCopier={boutonCopier} />
              <div className="flex justify-end">
                <Dialog.Close className={BOUTON_SECONDAIRE}>Fermer</Dialog.Close>
              </div>
            </>
          ) : (
            <>
              <Dialog.Title className="text-xl font-bold break-words">
                Créer un nouveau lien d&apos;accès pour {nom}&nbsp;?
              </Dialog.Title>
              <Dialog.Description className="text-base leading-7">
                Tout lien d&apos;accès de {nom} encore inutilisé cessera de fonctionner. Le nouveau lien, valable
                72&nbsp;heures, ne s&apos;affichera qu&apos;une fois. Utilisez-le si la personne n&apos;a pas reçu son lien,
                l&apos;a laissé expirer ou a oublié son mot de passe.
              </Dialog.Description>
              {erreur ? (
                <p role="alert" className="rounded-lg border border-donnee-alerte px-3 py-2 text-sm">
                  {erreur}
                </p>
              ) : null}
              <div className="flex flex-wrap justify-end gap-3">
                <Dialog.Close disabled={enCours} className={BOUTON_SECONDAIRE}>
                  Annuler
                </Dialog.Close>
                <button
                  type="button"
                  onClick={() => void confirmer()}
                  disabled={enCours}
                  aria-busy={enCours}
                  className={BOUTON_PRINCIPAL}
                >
                  {enCours ? <LoaderCircle aria-hidden="true" className="size-4 animate-spin" /> : null}
                  Créer le lien
                </button>
              </div>
            </>
          )}
        </Dialog.Popup>
      </Dialog.Portal>
    </Dialog.Root>
  );
}
