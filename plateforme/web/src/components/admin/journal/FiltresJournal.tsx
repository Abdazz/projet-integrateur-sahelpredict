import Link from "next/link";
import type { ParametresJournal } from "@/lib/admin/journal";
import type { components } from "@/lib/api/types";

type Action = components["schemas"]["ActionJournal"];

const CHAMP =
  "block h-11 w-full rounded-lg border border-bordure-forte bg-fond px-3 text-base focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-marque";

/**
 * Filtres du journal : formulaire GET (envoi par la touche Entrée ou le bouton), tout passe par l'adresse, sans
 * JavaScript. La liste des actions vient de l'API.
 */
export function FiltresJournal({ parametres, actions }: { parametres: ParametresJournal; actions: Action[] }) {
  const filtre = parametres.action || parametres.du || parametres.au || parametres.acteur;
  return (
    <form action="/admin/journal" method="get" role="search" aria-label="Filtrer le journal" className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
      <div className="min-w-0 space-y-1">
        <label htmlFor="filtre-action" className="block text-sm font-bold">
          Action
        </label>
        <select id="filtre-action" name="action" defaultValue={parametres.action ?? ""} className={CHAMP}>
          <option value="">Toutes les actions</option>
          {actions.map((a) => (
            <option key={a.valeur} value={a.valeur}>
              {a.libelle}
            </option>
          ))}
        </select>
      </div>
      <div className="min-w-0 space-y-1">
        <label htmlFor="filtre-du" className="block text-sm font-bold">
          Du
        </label>
        <input id="filtre-du" name="du" type="date" defaultValue={parametres.du ?? ""} className={CHAMP} />
      </div>
      <div className="min-w-0 space-y-1">
        <label htmlFor="filtre-au" className="block text-sm font-bold">
          Au
        </label>
        <input id="filtre-au" name="au" type="date" defaultValue={parametres.au ?? ""} className={CHAMP} />
      </div>
      <div className="min-w-0 space-y-1">
        <label htmlFor="filtre-acteur" className="block text-sm font-bold">
          Acteur (nom ou courriel)
        </label>
        <input
          id="filtre-acteur"
          name="acteur"
          type="search"
          defaultValue={parametres.acteur ?? ""}
          maxLength={200}
          autoComplete="off"
          className={CHAMP}
        />
      </div>
      <div className="flex flex-wrap items-center gap-3 sm:col-span-2 lg:col-span-4">
        <button
          type="submit"
          className="inline-flex h-11 items-center rounded-lg bg-marque px-5 text-base font-bold text-primary-foreground hover:opacity-90 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-marque"
        >
          Filtrer
        </button>
        {filtre ? (
          <Link href="/admin/journal" className="inline-flex h-11 items-center font-bold text-marque underline underline-offset-4">
            Effacer les filtres
          </Link>
        ) : null}
      </div>
    </form>
  );
}
