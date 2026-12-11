import type { components } from "@/lib/api/types";

type Qualite = components["schemas"]["Qualite"];

const nb = (n: number) => String(n);

/**
 * Qualité des prix de ce marché sur les 24 derniers mois, par céréale, avec ce que chaque mot veut dire.
 * Les valeurs figées sont neutralisées dans le modèle ; les variations suspectes sont gardées mais signalées.
 */
export function QualiteDonnees({
  qualite,
  libelles,
}: {
  qualite: Record<string, Qualite>;
  /** Libellé de chaque céréale (celui de l'API) ; le code à défaut. */
  libelles: Record<string, string>;
}) {
  const codes = Object.keys(qualite);
  return (
    <section aria-labelledby="titre-qualite" className="space-y-3">
      <h2 id="titre-qualite" className="text-xl font-bold">Qualité des données</h2>
      <p className="max-w-3xl text-base text-texte-doux">Nombre de mois concernés sur les 24 derniers mois.</p>
      <div className="overflow-hidden rounded-lg border border-bordure">
        <table className="w-full border-collapse text-left text-sm">
          <caption className="sr-only">Qualité des prix sur 24 mois, par céréale</caption>
          <thead>
            <tr className="border-b border-bordure bg-surface">
              <th scope="col" className="px-3 py-2 font-bold">Céréale</th>
              <th scope="col" className="px-3 py-2 text-right font-bold">Figées</th>
              <th scope="col" className="px-3 py-2 text-right font-bold">Suspectes</th>
              <th scope="col" className="px-3 py-2 text-right font-bold">Manquants</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-bordure">
            {codes.map((c) => (
              <tr key={c}>
                <th scope="row" className="px-3 py-2 font-bold capitalize">{libelles[c] ?? c}</th>
                <td className="px-3 py-2 text-right tabular-nums">{nb(qualite[c].figees_24m)}</td>
                <td className="px-3 py-2 text-right tabular-nums">{nb(qualite[c].suspects_24m)}</td>
                <td className="px-3 py-2 text-right tabular-nums">{nb(qualite[c].manquants_24m)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <dl className="grid max-w-4xl gap-x-8 gap-y-3 text-sm md:grid-cols-3">
        <div>
          <dt className="font-bold">Valeur figée</dt>
          <dd className="text-texte-doux">
            Le même prix répété pendant 4 mois ou plus : il n&apos;a sans doute pas été relevé de nouveau. Le modèle ne s&apos;en sert pas.
          </dd>
        </div>
        <div>
          <dt className="font-bold">Variation suspecte</dt>
          <dd className="text-texte-doux">
            Un changement de prix très brusque. Il est conservé, car il peut être réel, mais il est signalé : à vérifier.
          </dd>
        </div>
        <div>
          <dt className="font-bold">Prix manquant</dt>
          <dd className="text-texte-doux">Aucun relevé ce mois-là. Le graphique laisse un trou, sans rien inventer.</dd>
        </div>
      </dl>
    </section>
  );
}
