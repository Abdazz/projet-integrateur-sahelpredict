import Link from "next/link";
import type { components } from "@/lib/api/types";
import { formatNombre } from "@/lib/format";
import { trierASurveiller } from "@/lib/reunion";
import { BadgeVariation } from "./BadgeVariation";

type Ligne = components["schemas"]["LignePrevision"];

const NOMBRE_AFFICHE = 8;

const prix = (n: number) => formatNombre(n, 0);

function Detail({ ligne }: { ligne: Ligne }) {
  if (ligne.prevision === null) {
    return <span>{ligne.motif_absence ?? "Prévision indisponible"}</span>;
  }
  const intervalle =
    ligne.borne_basse !== null && ligne.borne_haute !== null
      ? ` (intervalle à 80\u00a0%\u00a0: ${prix(ligne.borne_basse)} à ${prix(ligne.borne_haute)})`
      : "";
  const autre =
    ligne.reference !== null ? `, référence (${ligne.libelle_reference})\u00a0: ${prix(ligne.reference)}` : "";
  return (
    <span>
      Prévu {prix(ligne.prevision)} FCFA/kg{intervalle}
      {autre}
    </span>
  );
}

/**
 * Les 8 premières lignes à surveiller : risques de hausse d'abord, puis variation décroissante.
 * Chaque ligne donne l'intervalle à 80 % et la valeur de l'autre méthode.
 */
export function ListeASurveiller({
  lignes,
  alertes,
  hrefTout,
}: {
  lignes: Ligne[];
  alertes: number;
  hrefTout: string;
}) {
  const premieres = trierASurveiller(lignes).slice(0, NOMBRE_AFFICHE);
  const intro =
    alertes === 0
      ? `Aucun risque de hausse ce mois-ci. Voici les ${premieres.length} plus fortes hausses prévues.`
      : alertes === 1
        ? "Un risque de hausse, puis les plus fortes hausses prévues."
        : `${alertes} risques de hausse, puis les plus fortes hausses prévues.`;

  return (
    <section aria-labelledby="titre-surveiller" className="min-w-0">
      <h2 id="titre-surveiller" className="text-xl font-bold">
        À surveiller
      </h2>
      <p className="mt-1 text-base text-texte-doux">{intro}</p>
      <ol className="mt-4 divide-y divide-bordure rounded-lg border border-bordure">
        {premieres.map((l) => (
          <li
            key={`${l.market_id}-${l.cereale}`}
            className="grid grid-cols-[6.5rem_minmax(0,1fr)] items-start gap-x-3 gap-y-1 px-4 py-3 sm:grid-cols-[7rem_minmax(0,1fr)] sm:gap-x-4"
          >
            <BadgeVariation variationPct={l.variation_pct} alerte={l.alerte} className="justify-center" />
            <div className="min-w-0">
              <p className="text-base font-bold">
                {l.marche} <span className="font-normal text-texte-doux">· {l.cereale_libelle}</span>
              </p>
              <p className="text-sm text-texte-doux">
                {l.region_libelle} · <Detail ligne={l} />
              </p>
            </div>
          </li>
        ))}
      </ol>
      <p className="mt-4">
        <Link href={hrefTout} className="font-bold text-marque underline underline-offset-4">
          Voir les {lignes.length} prévisions
        </Link>
      </p>
    </section>
  );
}
