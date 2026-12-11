"use client";

import { ArrowDownWideNarrow, ArrowUpNarrowWide, ChevronDown, Search } from "lucide-react";
import { useId } from "react";
import type { ParametresListe, Sens, Tri } from "@/lib/liste";

type Option = { valeur: string; libelle: string };

const TRIS: { valeur: Tri; libelle: string }[] = [
  { valeur: "priorite", libelle: "Priorité (risques de hausse d'abord)" },
  { valeur: "variation", libelle: "Variation prévue" },
  { valeur: "largeur", libelle: "Largeur de l'intervalle" },
  { valeur: "nom", libelle: "Nom du marché" },
];

const CHAMP =
  "h-10 rounded-lg border border-bordure-forte bg-fond px-3 text-sm text-texte focus-visible:outline-2 focus-visible:outline-offset-1 focus-visible:outline-marque";

function basculer(liste: string[], valeur: string): string[] {
  return liste.includes(valeur) ? liste.filter((v) => v !== valeur) : [...liste, valeur];
}

/** Recherche, filtres (régions, céréales, risques de hausse, marchés suivis) et tri. Tout passe par `onChange(patch)`. */
export function FiltresPrevisions({
  params,
  regions,
  cereales,
  recherche,
  onRecherche,
  onChange,
  onReinitialiser,
  actifs,
  avecSuivis = false,
}: {
  params: ParametresListe;
  regions: Option[];
  cereales: Option[];
  recherche: string;
  onRecherche: (valeur: string) => void;
  onChange: (patch: Partial<ParametresListe>) => void;
  onReinitialiser: () => void;
  actifs: boolean;
  /** Case « Seulement mes marchés suivis » (absente si les marchés suivis sont inconnus ou hors sujet). */
  avecSuivis?: boolean;
}) {
  const id = useId();
  const descendant = params.sens === "desc";
  const SensIcone = descendant ? ArrowDownWideNarrow : ArrowUpNarrowWide;

  return (
    <form role="search" aria-label="Filtrer les prévisions" onSubmit={(e) => e.preventDefault()} className="space-y-4">
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-[minmax(0,1fr)_auto]">
        <div className="space-y-1">
          <label htmlFor={`${id}-q`} className="text-sm font-bold">
            Rechercher un marché
          </label>
          <div className="relative">
            <Search aria-hidden="true" className="pointer-events-none absolute top-1/2 left-3 size-4 -translate-y-1/2 text-texte-doux" />
            <input
              id={`${id}-q`}
              type="search"
              value={recherche}
              onChange={(e) => onRecherche(e.target.value)}
              autoComplete="off"
              className={`${CHAMP} w-full pl-9`}
            />
          </div>
        </div>
        <div className="space-y-1">
          <label htmlFor={`${id}-tri`} className="text-sm font-bold">
            Trier par
          </label>
          <div className="flex gap-2">
            <select
              id={`${id}-tri`}
              value={params.tri}
              onChange={(e) => onChange({ tri: e.target.value as Tri, sens: e.target.value === "nom" ? "asc" : "desc" })}
              className={`${CHAMP} min-w-0 flex-1 lg:w-72`}
            >
              {TRIS.map((t) => (
                <option key={t.valeur} value={t.valeur}>
                  {t.libelle}
                </option>
              ))}
            </select>
            <button
              type="button"
              onClick={() => onChange({ sens: (descendant ? "asc" : "desc") as Sens })}
              aria-label={`Sens du tri : ${descendant ? "décroissant" : "croissant"}. Inverser`}
              className={`${CHAMP} inline-flex w-10 cursor-pointer items-center justify-center px-0 hover:bg-surface`}
            >
              <SensIcone aria-hidden="true" className="size-4" />
            </button>
          </div>
        </div>
      </div>

      <div className="flex flex-wrap items-start gap-x-6 gap-y-3">
        <fieldset className="flex flex-wrap items-center gap-x-4 gap-y-2">
          <legend className="sr-only">Céréales</legend>
          <span aria-hidden="true" className="text-sm font-bold">
            Céréale
          </span>
          {cereales.map((c) => (
            <label key={c.valeur} className="flex min-h-8 cursor-pointer items-center gap-2 text-sm">
              <input
                type="checkbox"
                checked={params.cereales.includes(c.valeur)}
                onChange={() => onChange({ cereales: basculer(params.cereales, c.valeur) })}
                className="size-4 cursor-pointer accent-marque"
              />
              {c.libelle}
            </label>
          ))}
        </fieldset>

        <label className="flex min-h-8 cursor-pointer items-center gap-2 text-sm">
          <input
            type="checkbox"
            checked={params.alertesSeules}
            onChange={(e) => onChange({ alertesSeules: e.target.checked })}
            className="size-4 cursor-pointer accent-marque"
          />
          Risques de hausse seulement
        </label>

        {avecSuivis ? (
          <label className="flex min-h-8 cursor-pointer items-center gap-2 text-sm">
            <input
              type="checkbox"
              checked={params.suivisSeuls}
              onChange={(e) => onChange({ suivisSeuls: e.target.checked })}
              className="size-4 cursor-pointer accent-marque"
            />
            Seulement mes marchés suivis
          </label>
        ) : null}

        <details className="group min-w-0">
          <summary className="inline-flex min-h-8 cursor-pointer list-none items-center gap-1.5 rounded-md text-sm font-bold focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-marque [&::-webkit-details-marker]:hidden">
            Régions{params.regions.length > 0 ? ` (${params.regions.length} choisie${params.regions.length > 1 ? "s" : ""})` : ""}
            <ChevronDown aria-hidden="true" className="size-4 transition-transform group-open:rotate-180" />
          </summary>
          <fieldset className="mt-2 rounded-lg border border-bordure p-3">
            <legend className="sr-only">Régions</legend>
            <div className="grid gap-x-6 gap-y-1 sm:grid-cols-2 lg:grid-cols-3">
              {regions.map((r) => (
                <label key={r.valeur} className="flex min-h-8 cursor-pointer items-center gap-2 text-sm">
                  <input
                    type="checkbox"
                    checked={params.regions.includes(r.valeur)}
                    onChange={() => onChange({ regions: basculer(params.regions, r.valeur) })}
                    className="size-4 cursor-pointer accent-marque"
                  />
                  {r.libelle}
                </label>
              ))}
            </div>
          </fieldset>
        </details>

        {actifs ? (
          <button
            type="button"
            onClick={onReinitialiser}
            className="min-h-8 cursor-pointer rounded-md text-sm font-bold text-marque underline underline-offset-4 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-marque"
          >
            Réinitialiser les filtres
          </button>
        ) : null}
      </div>
    </form>
  );
}
