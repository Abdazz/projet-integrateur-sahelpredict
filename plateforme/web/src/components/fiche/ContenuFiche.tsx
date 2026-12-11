"use client";

import { useState } from "react";
import type { components } from "@/lib/api/types";
import { CartesCereales } from "./CartesCereales";
import { GraphiqueSerie } from "./GraphiqueSerie";
import { PrevisionsPassees } from "./PrevisionsPassees";
import { useSelection } from "@/lib/use-selection";

type Ligne = components["schemas"]["LignePrevision"];
type Point = components["schemas"]["PointSerie"];
type Passee = components["schemas"]["PrevisionPassee"];

export type DonneesCereale = { code: string; libelle: string; points: Point[] | null; passees: Passee[] | null };

/**
 * Partie interactive de la fiche : cartes par céréale, sélection, graphique et prévisions passées de
 * la céréale choisie.
 */
export function ContenuFiche({
  marche,
  lignes,
  apercus,
  cereales,
  moisReunion,
  reference,
  message,
}: {
  marche: string;
  lignes: Ligne[];
  apercus: Ligne[];
  cereales: DonneesCereale[];
  moisReunion: string;
  reference: boolean;
  /** Texte affiché à la place des cartes quand il n'y a aucune prévision (données trop anciennes). */
  message: string | null;
}) {
  const [choisie, setChoisie] = useState(cereales[0]?.code ?? "mil");
  const selection = useSelection(lignes, moisReunion);
  const courante = cereales.find((c) => c.code === choisie) ?? cereales[0];
  if (!courante) return null;

  return (
    <div className="space-y-10">
      {selection.erreur ? (
        <p role="alert" className="rounded-lg border border-bordure border-l-[6px] border-l-donnee-alerte bg-surface px-4 py-3 text-sm">
          {selection.erreur}
        </p>
      ) : null}

      {lignes.length > 0 ? (
        <CartesCereales
          lignes={lignes}
          apercus={apercus}
          choisie={choisie}
          onChoisir={setChoisie}
          reference={reference}
          selection={selection}
        />
      ) : (
        <p className="max-w-2xl text-base leading-7">{message}</p>
      )}

      <section aria-labelledby="titre-graphique" className="space-y-3">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <h2 id="titre-graphique" className="text-xl font-bold">
            Prix du {courante.libelle} à {marche}
          </h2>
          <div role="group" aria-label="Céréale du graphique" className="inline-flex divide-x divide-bordure-forte overflow-hidden rounded-lg border border-bordure-forte">
            {cereales.map((c) => (
              <button
                key={c.code}
                type="button"
                aria-pressed={c.code === choisie}
                onClick={() => setChoisie(c.code)}
                className={`h-10 cursor-pointer px-4 text-sm font-bold capitalize focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-marque ${
                  c.code === choisie ? "bg-marque text-primary-foreground" : "bg-fond text-texte hover:bg-surface"
                }`}
              >
                {c.libelle}
              </button>
            ))}
          </div>
        </div>
        {courante.points === null ? (
          <p role="status" className="rounded-lg border border-bordure bg-surface p-4 text-base">
            Données indisponibles pour le moment.
          </p>
        ) : (
          <GraphiqueSerie
            key={courante.code}
            points={courante.points}
            ligne={lignes.find((l) => l.cereale === courante.code)}
            cereale={courante.libelle}
            marche={marche}
            reference={reference}
          />
        )}
      </section>

      <PrevisionsPassees passees={courante.passees} cereale={courante.libelle} />
    </div>
  );
}
