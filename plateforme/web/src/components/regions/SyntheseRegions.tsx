import { BadgeVariation } from "@/components/reunion/BadgeVariation";
import type { components } from "@/lib/api/types";

type Synthese = components["schemas"]["SyntheseRegion"];

const ORDRE_CEREALES = ["mil", "sorgho", "mais"];

export type Groupe = { region: string; libelle: string; lignes: Synthese[] };

/** Regroupe la synthèse par région (ordre de l'API), céréales dans l'ordre mil, sorgho, maïs. */
export function grouperParRegion(donnees: readonly Synthese[]): Groupe[] {
  const groupes = new Map<string, Groupe>();
  for (const d of donnees) {
    const g = groupes.get(d.region) ?? { region: d.region, libelle: d.region_libelle, lignes: [] };
    g.lignes.push(d);
    groupes.set(d.region, g);
  }
  const rang = (c: string) => (ORDRE_CEREALES.includes(c) ? ORDRE_CEREALES.indexOf(c) : 99);
  return [...groupes.values()].map((g) => ({ ...g, lignes: [...g.lignes].sort((a, b) => rang(a.cereale) - rang(b.cereale)) }));
}

function Alertes({ ligne }: { ligne: Synthese }) {
  if (ligne.alertes === 0) return <span className="text-texte-doux">Aucun risque de hausse</span>;
  return (
    <span className="font-bold">
      {ligne.alertes} {ligne.alertes > 1 ? "risques de hausse" : "risque de hausse"}
    </span>
  );
}

function Marches({ ligne }: { ligne: Synthese }) {
  return ligne.marches_en_alerte.length > 0 ? (
    <span>{ligne.marches_en_alerte.join(", ")}</span>
  ) : (
    <span className="text-texte-doux">Aucun</span>
  );
}

function Variation({ ligne }: { ligne: Synthese }) {
  return ligne.variation_moyenne_pct === null ? (
    <span className="text-texte-doux">Pas de prévision</span>
  ) : (
    <BadgeVariation variationPct={ligne.variation_moyenne_pct} alerte={false} />
  );
}

/**
 * Synthèse par région et céréale : tableau dès 768 px, une carte par région en dessous.
 * `libelles` donne le nom affiché de chaque céréale (celui de l'API).
 */
export function SyntheseRegions({
  donnees,
  libelles,
}: {
  donnees: readonly Synthese[];
  libelles: ReadonlyMap<string, string>;
}) {
  const groupes = grouperParRegion(donnees);
  const nom = (c: string) => libelles.get(c) ?? c;

  return (
    <>
      <div className="hidden overflow-x-auto rounded-lg border border-bordure md:block">
        <table className="w-full border-collapse text-left text-sm">
          <caption className="sr-only">
            Risques de hausse, variation moyenne prévue et marchés concernés, par région et par céréale
          </caption>
          <thead className="bg-surface">
            <tr>
              <th scope="col" className="px-4 py-3 font-bold">Région</th>
              <th scope="col" className="px-4 py-3 font-bold">Céréale</th>
              <th scope="col" className="px-4 py-3 font-bold">Risques de hausse</th>
              <th scope="col" className="px-4 py-3 font-bold">Variation moyenne prévue</th>
              <th scope="col" className="px-4 py-3 font-bold">Marchés concernés</th>
            </tr>
          </thead>
          {groupes.map((g) => (
            <tbody key={g.region} className="border-t border-bordure">
              {g.lignes.map((l, i) => (
                <tr key={l.cereale} className={i > 0 ? "border-t border-bordure/60" : ""}>
                  {i === 0 ? (
                    <th scope="rowgroup" rowSpan={g.lignes.length} className="border-r border-bordure bg-surface px-4 py-3 align-top text-base font-bold">
                      {g.libelle}
                    </th>
                  ) : null}
                  <th scope="row" className="px-4 py-3 font-normal">{nom(l.cereale)}</th>
                  <td className="px-4 py-3"><Alertes ligne={l} /></td>
                  <td className="px-4 py-3"><Variation ligne={l} /></td>
                  <td className="px-4 py-3"><Marches ligne={l} /></td>
                </tr>
              ))}
            </tbody>
          ))}
        </table>
      </div>

      <ul className="space-y-4 md:hidden">
        {groupes.map((g) => (
          <li key={g.region} className="space-y-3 rounded-lg border border-bordure bg-surface p-4">
            <h3 className="text-lg font-bold">{g.libelle}</h3>
            <ul className="divide-y divide-bordure">
              {g.lignes.map((l) => (
                <li key={l.cereale} className="space-y-1.5 py-3 first:pt-0 last:pb-0">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <p className="font-bold">{nom(l.cereale)}</p>
                    <Variation ligne={l} />
                  </div>
                  <p className="text-sm"><Alertes ligne={l} /></p>
                  {l.marches_en_alerte.length > 0 ? (
                    <p className="text-sm">
                      <span className="text-texte-doux">Marchés concernés : </span>
                      <Marches ligne={l} />
                    </p>
                  ) : null}
                </li>
              ))}
            </ul>
          </li>
        ))}
      </ul>
    </>
  );
}
