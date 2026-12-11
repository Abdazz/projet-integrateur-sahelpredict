"use client";

import { EyeOff } from "lucide-react";
import { useState } from "react";
import { TableauPrevisions } from "@/components/liste/TableauPrevisions";
import type { components } from "@/lib/api/types";
import { formatMois } from "@/lib/format";

type Ligne = components["schemas"]["LignePrevision"];

const NBSP = " ";

export const MENTION_APERCU = `Aperçu${NBSP}: ces prévisions ne sont visibles d'aucun analyste tant qu'elles ne sont pas publiées.`;
/** Mention selon le statut (codes de l'API) : celle de l'aperçu pour un brouillon. */
const MENTIONS: Record<string, string> = {
  publiee: `Prévisions publiées${NBSP}: elles sont visibles par tous les utilisateurs.`,
  abandonnee: `Publication abandonnée${NBSP}: ces prévisions n'ont jamais été visibles des analystes.`,
};

const HORIZONS = [3, 4] as const;

/**
 * Aperçu des prévisions d'une publication, à 3 ou 4 mois, avec la liste des pages des analystes (intervalle à 80 %,
 * autre méthode, motif des lignes sans prévision), sans sélection ni export.
 */
export function ApercuPrevisions({
  apercuH3,
  apercuH4,
  statut = "brouillon",
}: {
  apercuH3: Ligne[];
  apercuH4: Ligne[];
  /** Statut de la publication (code de l'API). */
  statut?: string;
}) {
  const [horizon, setHorizon] = useState<3 | 4>(3);
  const lignes = horizon === 3 ? apercuH3 : apercuH4;
  const premiere = lignes[0];

  return (
    <section aria-labelledby="titre-apercu" className="space-y-4">
      <h2 id="titre-apercu" className="text-xl font-bold">
        Aperçu des prévisions
      </h2>
      <p className="flex max-w-3xl items-start gap-2 rounded-lg border border-bordure border-l-[6px] border-l-donnee-hausse bg-surface px-4 py-3 text-base leading-7">
        <EyeOff aria-hidden="true" className="mt-1 size-5 shrink-0" />
        <span>{MENTIONS[statut] ?? MENTION_APERCU}</span>
      </p>
      <div role="group" aria-label="Horizon de l'aperçu" className="inline-flex rounded-lg border border-bordure-forte p-1">
        {HORIZONS.map((h) => (
          <button
            key={h}
            type="button"
            aria-pressed={horizon === h}
            onClick={() => setHorizon(h)}
            className={`inline-flex min-h-11 min-w-24 items-center justify-center rounded-md px-4 text-base font-bold focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-marque ${
              horizon === h ? "bg-marque text-primary-foreground" : "text-texte hover:bg-surface"
            }`}
          >
            {`${h} mois`}
          </button>
        ))}
      </div>
      {premiere ? (
        <>
          <p className="text-base">
            Mois cible{NBSP}: <span className="font-bold">{formatMois(premiere.mois_cible)}</span> (origine{NBSP}: {formatMois(premiere.mois_origine)}).
          </p>
          {/* moisReunion ne sert qu'à la sélection et à l'export, masqués ici (sansSelection) : le mois cible suffit. */}
          <TableauPrevisions
            key={horizon}
            lignes={lignes}
            etat="modele"
            moisReunion={premiere.mois_cible}
            reunion={null}
            sansSelection
          />
        </>
      ) : (
        <p className="text-base leading-7">Aucune prévision à {horizon}{NBSP}mois pour cette publication.</p>
      )}
    </section>
  );
}
