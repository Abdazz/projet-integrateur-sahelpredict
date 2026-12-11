import { BadgeNiveau } from "@/components/admin/BadgeNiveau";
import type { components } from "@/lib/api/types";
import { formatMois, formatNombre } from "@/lib/format";

type Rapport = components["schemas"]["RapportQualite"];
type Controle = components["schemas"]["ControleSortie"];

const NBSP = " ";

/**
 * Titres des colonnes des détails. L'API ne fournit que des clés techniques pour ces colonnes : seules les clés
 * connues sont traduites, une clé inconnue est affichée telle quelle.
 */
const COLONNES: Record<string, string> = {
  marche: "Marché",
  market_id: "Identifiant du marché",
  cereale: "Céréale",
  mois: "Mois",
  ancien: "Ancien prix (FCFA/kg)",
  nouveau: "Nouveau prix (FCFA/kg)",
  variable: "Variable",
  nombre: "Lignes hors de l'intervalle",
  mention: "Mention",
};

const MOIS = /^\d{4}-(0[1-9]|1[0-2])$/;

/** Colonnes des détails, dans l'ordre de première apparition ; l'identifiant est omis quand le nom du marché est là. */
function colonnes(details: Controle["details"]): string[] {
  const vues: string[] = [];
  for (const d of details) for (const k of Object.keys(d)) if (!vues.includes(k)) vues.push(k);
  return vues.includes("marche") ? vues.filter((k) => k !== "market_id") : vues;
}

function valeur(cle: string, v: unknown, cereales: Record<string, string>): string {
  if (v === null || v === undefined || v === "") return "non disponible";
  if (Array.isArray(v)) return v.map((x) => valeur(cle, x, cereales)).join(", ");
  if (typeof v === "number") return Number.isInteger(v) ? formatNombre(v, 0) : formatNombre(v, 1);
  if (typeof v === "string") {
    // Libellé de la céréale fourni par l'API (lignes de l'aperçu) ; à défaut, le code tel quel.
    if (cle === "cereale") return cereales[v] ?? v;
    return MOIS.test(v) ? formatMois(v) : v;
  }
  if (typeof v === "boolean") return v ? "oui" : "non";
  return JSON.stringify(v);
}

function Details({ controle, cereales }: { controle: Controle; cereales: Record<string, string> }) {
  const n = controle.details.length;
  if (n === 0) return null;
  const cles = colonnes(controle.details);
  return (
    <details className="group rounded-md border border-bordure bg-fond">
      <summary className="flex min-h-11 cursor-pointer items-center px-3 text-sm font-bold focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-marque">
        Détails ({formatNombre(n, 0)} {n > 1 ? "lignes" : "ligne"})
      </summary>
      {/* Zone défilante atteignable au clavier (tableau large sur petit écran, ou long). */}
      <div
        tabIndex={0}
        role="region"
        aria-label={`Lignes concernées${NBSP}: ${controle.libelle}`}
        className="max-h-96 overflow-auto border-t border-bordure focus-visible:outline-2 focus-visible:outline-offset-[-2px] focus-visible:outline-marque"
      >
        <table className="w-full border-collapse text-left text-sm">
          <caption className="sr-only">Lignes concernées{NBSP}: {controle.libelle}</caption>
          <thead className="sticky top-0 bg-surface">
            <tr className="border-b border-bordure">
              {cles.map((k) => (
                <th key={k} scope="col" className="px-3 py-2 font-bold whitespace-nowrap">
                  {COLONNES[k] ?? k}
                </th>
              ))}
            </tr>
          </thead>
          <tbody className="divide-y divide-bordure">
            {controle.details.map((d, i) => (
              <tr key={i}>
                {cles.map((k) => (
                  <td key={k} className="px-3 py-1.5 tabular-nums">
                    {valeur(k, d[k], cereales)}
                  </td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </details>
  );
}

/**
 * Rapport de qualité d'une préparation : niveau global, puis un bloc par contrôle (pastille de niveau, message de
 * l'API, détails repliés dans un tableau). Libellés et messages viennent de l'API.
 */
export function RapportQualite({ rapport, cereales = {} }: { rapport: Rapport | null; cereales?: Record<string, string> }) {
  return (
    <section aria-labelledby="titre-rapport" className="space-y-4">
      <h2 id="titre-rapport" className="text-xl font-bold">
        Rapport de qualité
      </h2>
      {rapport === null ? (
        <p className="text-base leading-7">Aucun rapport de qualité pour cette publication (publication sans préparation).</p>
      ) : (
        <>
          <p className="flex flex-wrap items-center gap-2 text-base">
            Niveau global{NBSP}: <BadgeNiveau niveau={rapport.niveau} libelle={rapport.niveau_libelle} />
          </p>
          <ul className="space-y-3">
            {rapport.controles.map((c) => (
              <li key={c.code} className="space-y-2 rounded-lg border border-bordure bg-surface p-4">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <h3 className="text-base font-bold">{c.libelle}</h3>
                  <BadgeNiveau niveau={c.niveau} libelle={c.niveau_libelle} />
                </div>
                <p className="text-base leading-7 break-words">{c.message}</p>
                <Details controle={c} cereales={cereales} />
              </li>
            ))}
          </ul>
        </>
      )}
    </section>
  );
}
