import type { ReactNode } from "react";
import { detailsLisibles } from "@/lib/admin/journal";
import type { components } from "@/lib/api/types";
import { formatDateHeure } from "@/lib/format";

type Entree = components["schemas"]["EntreeJournalSortie"];

const NBSP = "\u00a0";

function Cellule({ etiquette, children }: { etiquette: string; children: ReactNode }) {
  return (
    <td className="block px-4 py-1.5 md:table-cell md:px-3 md:py-3 md:align-top">
      <span className="block text-sm font-bold text-texte-doux md:hidden">{etiquette}</span>
      {children}
    </td>
  );
}

function Details({ details }: { details: Entree["details"] }) {
  const paires = detailsLisibles(details);
  if (paires.length === 0) return <span className="text-texte-doux">aucun</span>;
  return (
    <dl className="space-y-0.5 text-sm">
      {paires.map((p) => (
        <div key={p.cle} className="break-words">
          <dt className="inline text-texte-doux">
            {p.libelle}
            {NBSP}:{" "}
          </dt>
          <dd className="inline">{p.valeur}</dd>
        </div>
      ))}
    </dl>
  );
}

/**
 * Entrées de la page courante : tableau à partir de 768 px, cartes en dessous (même structure que les comptes).
 * Libellés d'action et d'acteur fournis par l'API ; date à l'heure de Ouagadougou (UTC).
 */
export function TableauJournal({ entrees }: { entrees: Entree[] }) {
  if (entrees.length === 0) {
    return <p className="max-w-2xl text-base leading-7">Aucune entrée du journal ne correspond à ces critères.</p>;
  }
  return (
    <table className="block w-full border-collapse text-left md:table">
      <caption className="sr-only">Journal d&apos;audit, les entrées les plus récentes d&apos;abord</caption>
      <thead className="sr-only md:not-sr-only md:table-header-group">
        <tr className="border-b border-bordure-forte text-sm">
          <th scope="col" className="px-3 py-2 font-bold">Date et heure</th>
          <th scope="col" className="px-3 py-2 font-bold">Acteur</th>
          <th scope="col" className="px-3 py-2 font-bold">Action</th>
          <th scope="col" className="px-3 py-2 font-bold">Cible</th>
          <th scope="col" className="px-3 py-2 font-bold">Détails</th>
          <th scope="col" className="px-3 py-2 font-bold">Adresse IP</th>
        </tr>
      </thead>
      <tbody className="block md:table-row-group">
        {entrees.map((e) => (
          <tr
            key={e.id}
            className="mb-4 block rounded-lg border border-bordure bg-surface py-2 md:mb-0 md:table-row md:rounded-none md:border-0 md:border-b md:bg-transparent md:py-0"
          >
            <th scope="row" className="block px-4 py-1.5 text-left font-normal md:table-cell md:min-w-40 md:px-3 md:py-3 md:align-top">
              <span className="block text-sm font-bold text-texte-doux md:hidden">Date et heure</span>
              <span>{formatDateHeure(e.le)}</span>
            </th>
            <Cellule etiquette="Acteur">
              <span className="break-words">{e.acteur_libelle}</span>
            </Cellule>
            <Cellule etiquette="Action">
              <span className="font-bold">{e.action_libelle}</span>
            </Cellule>
            <Cellule etiquette="Cible">
              <span className="break-words">{e.cible ?? "aucune"}</span>
            </Cellule>
            <Cellule etiquette="Détails">
              <Details details={e.details} />
            </Cellule>
            <Cellule etiquette="Adresse IP">
              <span className="break-all">{e.ip ?? "non enregistrée"}</span>
            </Cellule>
          </tr>
        ))}
      </tbody>
    </table>
  );
}
