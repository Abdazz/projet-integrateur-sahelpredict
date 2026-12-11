import type { components } from "@/lib/api/types";
import { formatMois, formatNombre, formatPct } from "@/lib/format";

type Passee = components["schemas"]["PrevisionPassee"];

const entier = (n: number) => formatNombre(n, 0);
const signe = (n: number) => `${n > 0 ? "+" : n < 0 ? "-" : ""}${formatNombre(Math.abs(n), 0)}`;
const date = (iso: string) =>
  new Date(iso).toLocaleDateString("fr-FR", { day: "numeric", month: "long", year: "numeric", timeZone: "UTC" });
const pct = (p: Passee) => (p.realise !== 0 ? formatPct((p.erreur / p.realise) * 100) : "non calculable");

/**
 * Prévisions déjà publiées pour cette céréale, comparées au prix relevé ensuite.
 * L'erreur est celle de la prévision à 3 mois : prévision moins prix réalisé.
 */
/** `passees` nul : l'appel a échoué ; on le dit, sans prétendre qu'aucune prévision n'existe. */
export function PrevisionsPassees({ passees, cereale }: { passees: Passee[] | null; cereale: string }) {
  const lignes = [...(passees ?? [])].sort((a, b) => b.mois_cible.localeCompare(a.mois_cible) || b.publiee_le.localeCompare(a.publiee_le));
  return (
    <section aria-labelledby="titre-passees" className="space-y-3">
      <h2 id="titre-passees" className="text-xl font-bold">
        Prévisions passées ({cereale})
      </h2>
      {passees === null ? (
        <p role="status" className="text-base">Données indisponibles pour le moment.</p>
      ) : lignes.length === 0 ? (
        <p className="text-base">Aucune prévision archivée n&apos;a encore été comparée à un prix publié.</p>
      ) : (
        <>
          <p className="max-w-3xl text-base text-texte-doux">
            Erreur de la prévision à 3 mois : prévision moins prix réalisé. Une erreur positive veut dire que le prix a été surestimé.
          </p>
          <div className="hidden overflow-hidden rounded-lg border border-bordure md:block">
            <table className="w-full border-collapse text-left text-sm">
              <caption className="sr-only">Prévisions à 3 mois comparées aux prix réalisés, {cereale}</caption>
              <thead>
                <tr className="border-b border-bordure bg-surface align-bottom">
                  <th scope="col" className="px-3 py-2 font-bold">Mois cible</th>
                  <th scope="col" className="px-3 py-2 text-right font-bold">Prévision <span className="block text-xs font-normal text-texte-doux">FCFA/kg</span></th>
                  <th scope="col" className="px-3 py-2 text-right font-bold">Prix réalisé <span className="block text-xs font-normal text-texte-doux">FCFA/kg</span></th>
                  <th scope="col" className="px-3 py-2 text-right font-bold">Erreur <span className="block text-xs font-normal text-texte-doux">FCFA/kg</span></th>
                  <th scope="col" className="px-3 py-2 text-right font-bold">Erreur <span className="block text-xs font-normal text-texte-doux">en %</span></th>
                  <th scope="col" className="px-3 py-2 font-bold">Publiée le</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-bordure">
                {lignes.map((p) => (
                  <tr key={`${p.mois_cible}-${p.publiee_le}`}>
                    <th scope="row" className="px-3 py-2 font-bold">{formatMois(p.mois_cible)}</th>
                    <td className="px-3 py-2 text-right tabular-nums">{entier(p.prevision)}</td>
                    <td className="px-3 py-2 text-right tabular-nums">{entier(p.realise)}</td>
                    <td className="px-3 py-2 text-right font-bold tabular-nums">{signe(p.erreur)}</td>
                    <td className="px-3 py-2 text-right tabular-nums">{pct(p)}</td>
                    <td className="px-3 py-2">{date(p.publiee_le)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <ul aria-label="Prévisions à 3 mois comparées aux prix réalisés" className="space-y-3 md:hidden">
            {lignes.map((p) => (
              <li key={`${p.mois_cible}-${p.publiee_le}`} className="rounded-lg border border-bordure p-4">
                <p className="text-base font-bold">{formatMois(p.mois_cible)}</p>
                <dl className="mt-2 grid grid-cols-2 gap-x-4 gap-y-2 text-sm">
                  <div><dt className="text-texte-doux">Prévision</dt><dd className="font-bold tabular-nums">{entier(p.prevision)} FCFA/kg</dd></div>
                  <div><dt className="text-texte-doux">Prix réalisé</dt><dd className="font-bold tabular-nums">{entier(p.realise)} FCFA/kg</dd></div>
                  <div><dt className="text-texte-doux">Erreur</dt><dd className="tabular-nums">{signe(p.erreur)} FCFA/kg ({pct(p)})</dd></div>
                  <div><dt className="text-texte-doux">Publiée le</dt><dd>{date(p.publiee_le)}</dd></div>
                </dl>
              </li>
            ))}
          </ul>
        </>
      )}
    </section>
  );
}
