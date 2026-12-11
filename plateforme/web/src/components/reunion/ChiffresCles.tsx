import type { components } from "@/lib/api/types";
import { classeVariation, sensVariation } from "@/lib/variation";
import { Compteur } from "./Compteur";

type Chiffres = components["schemas"]["Chiffres"];
type Ligne = components["schemas"]["LignePrevision"];

const CEREALES = ["mil", "sorgho", "mais"] as const;

const COULEURS = {
  alerte: "bg-donnee-alerte",
  hausse: "bg-donnee-hausse",
  baisse: "bg-donnee-baisse",
  stable: "bg-donnee-stable",
  aucune: "bg-transparent border border-bordure-forte",
} as const;

/**
 * Chiffres clés de la réunion : risques de hausse (le chiffre qui compte), marchés suivis et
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
            <p className="mt-2 text-sm text-texte-doux">marchés suivis</p>
          </div>
        </div>

        <div className="p-5">
          <p className="mb-3 text-sm text-texte-doux">Variation moyenne prévue sur les marchés suivis</p>
          <ul className="grid gap-y-3 sm:grid-cols-3 sm:gap-x-3">
            {CEREALES.map((cle) => {
              const v = chiffres.variation_moyenne_pct[cle];
              const classe = classeVariation(v, false);
              const sens = sensVariation(v);
              return (
                <li key={cle} className="flex min-w-0 items-baseline justify-between gap-3 sm:block">
                  <p className="text-sm font-bold">{libelleCereale(cle)}</p>
                  <p className="flex items-baseline gap-1.5 sm:mt-1 text-2xl font-bold tabular-nums">
                    {v === null ? (
                      <span className="text-base font-normal text-texte-doux">pas de prévision</span>
                    ) : (
                      <>
                        <span
                          aria-hidden="true"
                          className={`inline-block size-2.5 shrink-0 self-center rounded-full ${COULEURS[classe]}`}
                        />
                        <span aria-hidden="true" className="text-sm">
                          {sens}
                        </span>
                        <Compteur valeur={v} format="pct" />
                      </>
                    )}
                  </p>
                </li>
              );
            })}
          </ul>
        </div>
      </div>
    </section>
  );
}
