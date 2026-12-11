import Link from "next/link";
import type { components } from "@/lib/api/types";
import { BadgeVariation } from "@/components/reunion/BadgeVariation";
import { formatNombre } from "@/lib/format";
import { avecReunion } from "@/lib/reunion";

type Voisin = components["schemas"]["Voisin"];

/** Les marchés les plus proches, avec la variation prévue de chaque céréale, pour situer ce marché. */
export function Voisins({ voisins, reunion }: { voisins: Voisin[]; reunion: string | null }) {
  if (voisins.length === 0) return null;
  return (
    <section aria-labelledby="titre-voisins" className="space-y-3">
      <h2 id="titre-voisins" className="text-xl font-bold">Marchés voisins</h2>
      <ul className="grid gap-4 md:grid-cols-3">
        {voisins.map((v) => (
          <li key={v.market_id} className="rounded-lg border border-bordure p-4">
            <p className="text-base font-bold">
              <Link
                href={avecReunion(`/marches/${v.market_id}`, reunion)}
                className="text-marque underline underline-offset-4 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-marque"
              >
                {v.nom}
              </Link>
            </p>
            <p className="text-sm text-texte-doux">
              {v.region_libelle}, à {formatNombre(v.distance_km, 0)} km
            </p>
            {v.lignes.length > 0 ? (
              <ul className="mt-3 space-y-2">
                {v.lignes.map((l) => (
                  <li key={l.cereale} className="flex items-center justify-between gap-3 text-sm">
                    <span className="capitalize">{l.cereale_libelle}</span>
                    <BadgeVariation variationPct={l.variation_pct} alerte={l.alerte} />
                  </li>
                ))}
              </ul>
            ) : (
              <p className="mt-3 text-sm text-texte-doux">Pas de prévision ce mois-ci.</p>
            )}
          </li>
        ))}
      </ul>
    </section>
  );
}
