"use client";

import { Star } from "lucide-react";
import { useRouter } from "next/navigation";
import { useRef, useState } from "react";
import { MessageErreur } from "@/components/formulaires/MessageErreur";
import { changerSuivi } from "@/lib/favoris";

/**
 * Suivre un marché (les trois céréales) depuis sa fiche : bascule optimiste, annulée si l'API refuse (message de
 * l'API en alerte), puis `router.refresh()` après succès pour que les données du serveur suivent. L'étoile porte la
 * couleur de la marque : c'est une préférence de l'utilisateur, jamais une donnée.
 */
export function BoutonSuivre({ marketId, suivi }: { marketId: number; suivi: boolean }) {
  const routeur = useRouter();
  const [actif, setActif] = useState(suivi);
  // État du serveur déjà repris : une nouvelle valeur de `suivi` (rafraîchissement, autre onglet) remplace l'état local.
  const [recu, setRecu] = useState(suivi);
  if (suivi !== recu) {
    setRecu(suivi);
    setActif(suivi);
  }
  const [erreur, setErreur] = useState<string | null>(null);
  const [enCours, setEnCours] = useState(false);
  const verrou = useRef(false);

  async function basculer() {
    if (verrou.current) return;
    verrou.current = true;
    const avant = actif;
    setEnCours(true);
    setErreur(null);
    setActif(!avant);
    const message = await changerSuivi(marketId, !avant);
    if (message === null) {
      routeur.refresh();
    } else {
      setActif(avant);
      setErreur(message);
    }
    setEnCours(false);
    verrou.current = false;
  }

  return (
    <div className="space-y-3">
      <button
        type="button"
        aria-pressed={actif}
        aria-busy={enCours}
        onClick={() => void basculer()}
        className={`inline-flex h-11 cursor-pointer items-center gap-2 rounded-lg border px-4 text-base font-bold text-texte hover:bg-surface focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-marque ${
          actif ? "border-marque bg-surface" : "border-bordure-forte bg-fond"
        }`}
      >
        <Star aria-hidden="true" className={`size-5 shrink-0 text-marque ${actif ? "fill-current" : ""}`} />
        {actif ? "Ne plus suivre ce marché" : "Suivre ce marché"}
      </button>
      <MessageErreur>{erreur}</MessageErreur>
    </div>
  );
}
