import Link from "next/link";
import { BadgeVariation } from "@/components/reunion/BadgeVariation";
import { EtiquetteReference } from "@/components/reunion/DetailPrevision";
import { formatNombre } from "@/lib/format";
import { aPrevision, hrefMarche, type EntiteCarte } from "@/lib/carte";

/**
 * Équivalent textuel de la carte : un tableau de liens, un marché par ligne, triés par région puis par nom.
 * C'est le chemin des lecteurs d'écran et du clavier (le canevas de la carte n'a pas de marqueurs focalisables).
 */
export function ListeMarches({
  entites,
  libelleCereale,
  reunion,
  etat,
}: {
  entites: readonly EntiteCarte[];
  libelleCereale: string;
  reunion: string | null;
  etat: string;
}) {
  const triees = [...entites].sort(
    (a, b) =>
      a.marche.region_libelle.localeCompare(b.marche.region_libelle, "fr") ||
      a.marche.nom.localeCompare(b.marche.nom, "fr"),
  );
  return (
    <div className="overflow-x-auto rounded-lg border border-bordure">
      <table className="w-full min-w-[34rem] border-collapse text-left text-sm">
        <caption className="px-4 py-3 text-left text-base font-bold">
          Marchés suivis, {libelleCereale.toLowerCase()}
          {etat === "reference" ? <EtiquetteReference className="ml-2" /> : null}
        </caption>
        <thead>
          <tr className="border-y border-bordure bg-surface">
            <th scope="col" className="px-4 py-2 font-bold">Marché</th>
            <th scope="col" className="px-4 py-2 font-bold">Région</th>
            <th scope="col" className="px-4 py-2 text-right font-bold">Dernier prix (FCFA/kg)</th>
            <th scope="col" className="px-4 py-2 text-right font-bold">Prévision (FCFA/kg)</th>
            <th scope="col" className="px-4 py-2 font-bold">Variation prévue</th>
          </tr>
        </thead>
        <tbody className="divide-y divide-bordure">
          {triees.map((e) => (
            <tr key={e.marche.market_id}>
              <th scope="row" className="px-4 py-2 font-normal">
                <Link
                  href={hrefMarche(e.marche.market_id, reunion)}
                  className="font-bold text-marque underline underline-offset-4"
                >
                  {e.marche.nom}
                </Link>
              </th>
              <td className="px-4 py-2">{e.marche.region_libelle}</td>
              <td className="px-4 py-2 text-right tabular-nums">
                {e.ligne && e.ligne.dernier_prix !== null ? formatNombre(e.ligne.dernier_prix, 0) : "non disponible"}
              </td>
              <td className="px-4 py-2 text-right tabular-nums">
                {e.ligne && aPrevision(e) && e.ligne.prevision !== null
                  ? formatNombre(e.ligne.prevision, 0)
                  : "pas de prévision"}
              </td>
              <td className="px-4 py-2">
                {e.ligne ? (
                  <BadgeVariation variationPct={e.ligne.variation_pct} alerte={e.ligne.alerte} />
                ) : (
                  <span className="text-texte-doux">pas de prévision</span>
                )}
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
