"use client";

import { Check, Plus } from "lucide-react";
import type { components } from "@/lib/api/types";
import { BadgeVariation } from "@/components/reunion/BadgeVariation";
import { EtiquetteReference } from "@/components/reunion/DetailPrevision";
import { formatMois, formatNombre } from "@/lib/format";

type Ligne = components["schemas"]["LignePrevision"];

const prix = (n: number) => `${formatNombre(n, 0)} FCFA/kg`;

function Valeur({ titre, children }: { titre: string; children: React.ReactNode }) {
  return (
    <div>
      <dt className="text-sm text-texte-doux">{titre}</dt>
      <dd className="mt-0.5 text-base tabular-nums">{children}</dd>
    </div>
  );
}

/**
 * Une carte par céréale : dernier prix, prévision et intervalle à 80 %, variation, autre méthode,
 * puis l'aperçu du mois suivant (horizon plus long, donc moins sûr) s'il existe.
 */
export function CartesCereales({
  lignes,
  apercus,
  choisie,
  onChoisir,
  reference,
  selection,
}: {
  lignes: Ligne[];
  apercus: Ligne[];
  choisie: string;
  onChoisir: (cereale: string) => void;
  reference: boolean;
  selection: { cochee: (c: string) => boolean; occupee: (c: string) => boolean; basculer: (l: Ligne) => void };
}) {
  return (
    <ul aria-label="Prévisions par céréale" className="grid gap-4 md:grid-cols-3">
      {lignes.map((l) => {
        const apercu = apercus.find((a) => a.cereale === l.cereale);
        const actif = l.cereale === choisie;
        const cochee = selection.cochee(l.cereale);
        return (
          <li
            key={l.cereale}
            className={`flex flex-col rounded-lg border p-4 ${actif ? "border-marque ring-1 ring-marque" : "border-bordure"}`}
          >
            <div className="flex items-start justify-between gap-3">
              <h2 className="text-xl font-bold capitalize">{l.cereale_libelle}</h2>
              <BadgeVariation variationPct={l.variation_pct} alerte={l.alerte} className="shrink-0" />
            </div>

            <dl className="mt-3 space-y-3">
              <Valeur titre="Dernier prix publié">
                {l.dernier_prix !== null ? (
                  <>
                    <span className="font-bold">{prix(l.dernier_prix)}</span>
                    <span className="block text-sm text-texte-doux">{formatMois(l.mois_origine)}</span>
                  </>
                ) : (
                  <span className="text-texte-doux">non disponible</span>
                )}
              </Valeur>
              {l.prevision !== null ? (
                <>
                  <Valeur titre={`Prévision pour ${formatMois(l.mois_cible)}`}>
                    <span className="text-2xl font-bold">{prix(l.prevision)}</span>
                    {reference ? <EtiquetteReference className="mt-1 ml-0 block w-fit" /> : null}
                  </Valeur>
                  <Valeur titre="Intervalle à 80 %">
                    {l.borne_basse !== null && l.borne_haute !== null ? (
                      `${formatNombre(l.borne_basse, 0)} à ${formatNombre(l.borne_haute, 0)} FCFA/kg`
                    ) : (
                      <span className="text-texte-doux">non disponible</span>
                    )}
                  </Valeur>
                  <Valeur titre={`Autre méthode (${l.libelle_reference})`}>
                    {l.reference !== null ? prix(l.reference) : <span className="text-texte-doux">non disponible</span>}
                  </Valeur>
                </>
              ) : (
                <Valeur titre="Prévision">
                  <span className="text-texte-doux">{l.motif_absence ?? "Prévision indisponible"}</span>
                </Valeur>
              )}
            </dl>

            {apercu && apercu.prevision !== null ? (
              <div className="mt-4 rounded-md bg-surface p-3">
                <h3 className="text-sm font-bold">Aperçu du mois suivant</h3>
                <p className="mt-0.5 text-xs text-texte-doux">
                  Prévision à {apercu.horizon} mois pour {formatMois(apercu.mois_cible)} : plus incertaine que la prévision principale.
                </p>
                <p className="mt-2 flex flex-wrap items-center gap-x-3 gap-y-1 tabular-nums">
                  <span className="font-bold">{prix(apercu.prevision)}</span>
                  <BadgeVariation variationPct={apercu.variation_pct} alerte={apercu.alerte} />
                </p>
                {apercu.borne_basse !== null && apercu.borne_haute !== null ? (
                  <p className="mt-1 text-sm text-texte-doux tabular-nums">
                    Intervalle à 80 % : {formatNombre(apercu.borne_basse, 0)} à {formatNombre(apercu.borne_haute, 0)}
                  </p>
                ) : null}
              </div>
            ) : null}

            <div className="mt-auto flex flex-col gap-2 pt-4">
              <button
                type="button"
                aria-pressed={actif}
                onClick={() => onChoisir(l.cereale)}
                className={`h-10 cursor-pointer rounded-lg border px-4 text-sm font-bold focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-marque ${
                  actif ? "border-marque bg-marque text-primary-foreground" : "border-bordure-forte bg-fond text-texte hover:bg-surface"
                }`}
              >
                {actif ? "Affiché sur le graphique" : "Voir sur le graphique"}
                <span className="sr-only"> : {l.cereale_libelle}</span>
              </button>
              <button
                type="button"
                aria-busy={selection.occupee(l.cereale)}
                onClick={() => selection.basculer(l)}
                className={`inline-flex h-10 cursor-pointer items-center justify-center gap-2 rounded-lg border px-4 text-sm font-bold focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-marque ${
                  cochee ? "border-marque bg-marque/10 text-marque" : "border-bordure-forte bg-fond text-texte hover:bg-surface"
                } ${selection.occupee(l.cereale) ? "cursor-progress opacity-60" : ""}`}
              >
                {cochee ? <Check aria-hidden="true" className="size-4" /> : <Plus aria-hidden="true" className="size-4" />}
                {cochee ? "Retirer de ma sélection" : "Ajouter à ma sélection"}
                <span className="sr-only"> : {l.marche}, {l.cereale_libelle}</span>
              </button>
            </div>
          </li>
        );
      })}
    </ul>
  );
}
