import type { components } from "@/lib/api/types";
import { formatNombre, formatPct } from "@/lib/format";
import { classeVariation, sensVariation } from "@/lib/variation";
import { Compteur } from "./Compteur";

type Chiffres = components["schemas"]["Chiffres"];
type Ligne = components["schemas"]["LignePrevision"];

const CEREALES = ["mil", "sorgho", "mais"] as const;

/** Phrase lue par les lecteurs d'écran : le nom de la céréale vient des lignes de l'API. */
function phrase(nom: string, v: number): string {
  const valeur = `${formatNombre(Math.abs(v), 1)}\u00a0%`;
  if (classeVariation(v, false) === "stable") return `${nom}\u00a0: variation moyenne stable (${formatPct(v)})`;
  return `${nom}\u00a0: ${v > 0 ? "hausse" : "baisse"} moyenne prévue de ${valeur}`;
}

/**
 * Chiffres clés de la réunion : risques de hausse (le chiffre qui compte), marchés couverts et
 * variation moyenne prévue par céréale. Les libellés des céréales viennent des lignes de l'API.
 */
export function ChiffresCles({ chiffres, lignes }: { chiffres: Chiffres; lignes: Ligne[] }) {
  const libelleCereale = (cle: string) =>
    lignes.find((l) => l.cereale === cle)?.cereale_libelle ?? cle;

  return (
    <section aria-labelledby="titre-chiffres" className="rounded-lg border border-bordure">
      <h2 id="titre-chiffres" className="sr-only">
        Chiffres clés
      </h2>
      <div className="grid lg:grid-cols-[minmax(0,5fr)_minmax(0,7fr)]">
        <div className="grid grid-cols-2 gap-x-6 border-b border-bordure p-5 lg:border-r lg:border-b-0">
          <div className="border-l-4 border-ocre pl-4">
            <p className="text-5xl leading-none font-bold tabular-nums">
              <Compteur valeur={chiffres.alertes} format="entier" />
            </p>
            <p className="mt-2 text-sm text-texte-doux">
              {chiffres.alertes === 1 ? "risque de hausse" : "risques de hausse"}
            </p>
          </div>
          <div className="pl-2">
            <p className="text-5xl leading-none font-bold tabular-nums">
              <Compteur valeur={chiffres.marches_suivis} format="entier" />
            </p>
            <p className="mt-2 text-sm text-texte-doux">marchés couverts</p>
          </div>
        </div>

        <div className="p-5">
          <p className="mb-3 text-sm text-texte-doux">Variation moyenne prévue sur les marchés couverts</p>
          <ul className="grid gap-y-3 sm:grid-cols-3 sm:gap-x-3">
            {CEREALES.map((cle) => {
              const v = chiffres.variation_moyenne_pct[cle];
              const nom = libelleCereale(cle);
              return (
                <li key={cle} className="min-w-0">
                  {v === null ? (
                    <span className="sr-only">{`${nom}\u00a0: pas de prévision`}</span>
                  ) : (
                    <span className="sr-only">{phrase(nom, v)}</span>
                  )}
                  <div
                    aria-hidden="true"
                    className="flex items-baseline justify-between gap-3 sm:block"
                  >
                    <p className="text-sm font-bold">{nom}</p>
                    <p className="flex items-baseline gap-1.5 text-2xl font-bold tabular-nums sm:mt-1">
                      {v === null ? (
                        <span className="text-base font-normal text-texte-doux">pas de prévision</span>
                      ) : (
                        <>
                          <span className="text-sm">{sensVariation(v)}</span>
                          <Compteur valeur={v} format="pct" />
                        </>
                      )}
                    </p>
                  </div>
                </li>
              );
            })}
          </ul>
        </div>
      </div>
    </section>
  );
}
