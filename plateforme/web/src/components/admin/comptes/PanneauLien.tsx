"use client";

import { Copy } from "lucide-react";
import { useId, useRef, useState, type Ref } from "react";
import { MENTION_COURRIEL, MENTION_LIEN, type LienAcces } from "@/lib/admin/comptes";
import { formatDateHeure } from "@/lib/format";

const COPIE_REUSSIE = "Lien copié.";
const COPIE_IMPOSSIBLE =
  "Copie automatique impossible\u00a0: le lien est sélectionné, copiez-le avec Ctrl+C (ou par un appui long sur mobile).";

/**
 * Lien d'accès remis une seule fois à l'administrateur : champ en lecture seule (sélectionnable), bouton
 * « Copier le lien », échéance et consignes. Le lien n'est conservé nulle part ailleurs : fermer le panneau le perd.
 */
export function PanneauLien({ resultat, refCopier }: { resultat: LienAcces; refCopier?: Ref<HTMLButtonElement> }) {
  const idChamp = useId();
  const champ = useRef<HTMLInputElement>(null);
  const [etatCopie, setEtatCopie] = useState("");

  function selectionner() {
    champ.current?.focus();
    champ.current?.setSelectionRange(0, resultat.lien.length);
  }

  async function copier() {
    try {
      await navigator.clipboard.writeText(resultat.lien);
      setEtatCopie(COPIE_REUSSIE);
    } catch {
      selectionner();
      setEtatCopie(COPIE_IMPOSSIBLE);
    }
  }

  return (
    <div className="space-y-3">
      <div className="space-y-1.5">
        <label htmlFor={idChamp} className="block text-sm font-bold">
          Lien d&apos;accès de {resultat.compte.nom}
        </label>
        <input
          ref={champ}
          id={idChamp}
          type="text"
          readOnly
          value={resultat.lien}
          onFocus={(e) => e.currentTarget.select()}
          spellCheck={false}
          autoComplete="off"
          className="block h-11 w-full min-w-0 rounded-lg border border-bordure-forte bg-surface px-3 font-mono text-sm text-texte focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-marque"
        />
      </div>
      <button
        ref={refCopier}
        type="button"
        onClick={() => void copier()}
        className="inline-flex min-h-11 items-center gap-2 rounded-lg bg-marque px-5 text-base font-bold text-primary-foreground hover:opacity-90 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-marque"
      >
        <Copy aria-hidden="true" className="size-4" />
        Copier le lien
      </button>
      <p role="status" className="min-h-6 text-sm">
        {etatCopie}
      </p>
      <div className="space-y-2 rounded-lg border border-bordure border-l-[6px] border-l-marque bg-surface px-4 py-3 text-base leading-7">
        <p className="font-bold">{MENTION_LIEN}</p>
        <p>Valable jusqu&apos;au {formatDateHeure(resultat.lien_expire_le)}.</p>
        {resultat.courriel_envoye ? <p>{MENTION_COURRIEL}</p> : null}
      </div>
    </div>
  );
}
