import Link from "next/link";
import { adresseComptes, type ParametresComptes, type Statut } from "@/lib/admin/comptes";
import type { components } from "@/lib/api/types";

type Compteurs = components["schemas"]["CompteursComptes"];

const LIBELLES_ONGLETS: { statut: Statut; libelle: string }[] = [
  { statut: "en_attente", libelle: "En attente" },
  { statut: "actif", libelle: "Actifs" },
  { statut: "desactive", libelle: "Désactivés" },
  { statut: "refuse", libelle: "Refusés" },
];

const CLASSES_ONGLET =
  "relative inline-flex h-11 items-center rounded-t-md px-3 text-sm whitespace-nowrap hover:bg-surface focus-visible:outline-2 focus-visible:outline-offset-[-2px] focus-visible:outline-marque";

/**
 * Onglets par statut (avec compteurs) et recherche. Tout passe par l'adresse : les onglets sont des liens et la
 * recherche un formulaire GET (envoi par la touche Entrée), sans JavaScript.
 */
export function FiltresComptes({ parametres, compteurs }: { parametres: ParametresComptes; compteurs: Compteurs }) {
  const { statut, suppression, recherche } = parametres;
  const base = { recherche, page: 1 };
  const total = compteurs.en_attente + compteurs.actif + compteurs.desactive + compteurs.refuse;
  const onglets = [
    { cle: "tous", libelle: `Tous (${total})`, href: adresseComptes({ ...base, suppression: false }), courant: !statut && !suppression },
    ...LIBELLES_ONGLETS.map((o) => ({
      cle: o.statut,
      libelle: `${o.libelle} (${compteurs[o.statut]})`,
      href: adresseComptes({ ...base, suppression: false, statut: o.statut }),
      courant: statut === o.statut,
    })),
    {
      cle: "suppression",
      libelle: `Suppressions demandées (${compteurs.suppression_demandee})`,
      href: adresseComptes({ ...base, suppression: true }),
      courant: suppression,
    },
  ];

  return (
    <div className="space-y-4">
      <nav aria-label="Statut des comptes" className="-mx-4 min-w-0 overflow-x-auto border-b border-bordure px-4 sm:mx-0 sm:overflow-visible sm:px-0">
        <ul className="flex w-max gap-1 pt-1 pb-1 sm:w-auto sm:flex-wrap sm:pb-0">
          {onglets.map((o) => (
            <li key={o.cle} className="shrink-0">
              <Link
                href={o.href}
                aria-current={o.courant ? "page" : undefined}
                className={`${CLASSES_ONGLET} ${
                  o.courant
                    ? "font-bold text-marque after:absolute after:inset-x-3 after:bottom-0 after:h-[3px] after:rounded-full after:bg-ocre"
                    : "text-texte"
                }`}
              >
                {o.libelle}
              </Link>
            </li>
          ))}
        </ul>
      </nav>

      <form action="/admin/comptes" method="get" role="search" className="flex max-w-xl flex-wrap items-end gap-3">
        {suppression ? <input type="hidden" name="suppression_demandee" value="true" /> : null}
        {statut ? <input type="hidden" name="statut" value={statut} /> : null}
        <div className="min-w-0 flex-1 basis-60 space-y-1">
          <label htmlFor="recherche-comptes" className="block text-sm font-bold">
            Rechercher un compte (nom, courriel ou organisation)
          </label>
          <input
            id="recherche-comptes"
            name="recherche"
            type="search"
            defaultValue={recherche}
            maxLength={200}
            autoComplete="off"
            className="block h-11 w-full rounded-lg border border-bordure-forte bg-fond px-3 text-base focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-marque"
          />
        </div>
        <button
          type="submit"
          className="inline-flex h-11 items-center rounded-lg bg-marque px-5 text-base font-bold text-primary-foreground hover:opacity-90 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-marque"
        >
          Rechercher
        </button>
        {recherche ? (
          <Link
            href={adresseComptes({ statut, suppression, recherche: "", page: 1 })}
            className="inline-flex h-11 items-center font-bold text-marque underline underline-offset-4"
          >
            Effacer la recherche
          </Link>
        ) : null}
      </form>
    </div>
  );
}
