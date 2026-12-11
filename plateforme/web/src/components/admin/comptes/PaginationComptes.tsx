import Link from "next/link";
import { adresseComptes, type ParametresComptes } from "@/lib/admin/comptes";

const LIEN =
  "inline-flex h-11 items-center rounded-lg border border-bordure-forte bg-fond px-4 text-base font-bold text-texte hover:bg-surface focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-marque";

/** Pagination par liens (25 comptes par page) : conserve statut et recherche. */
export function PaginationComptes({ parametres, total, parPage }: { parametres: ParametresComptes; total: number; parPage: number }) {
  const pages = Math.max(1, Math.ceil(total / parPage));
  const { page } = parametres;
  return (
    <nav aria-label="Pagination des comptes" className="flex flex-wrap items-center gap-3">
      {page > 1 ? (
        <Link href={adresseComptes({ ...parametres, page: Math.min(page - 1, pages) })} rel="prev" className={LIEN}>
          Page précédente
        </Link>
      ) : null}
      <p className="text-base tabular-nums">
        Page {Math.min(page, pages)} sur {pages}
      </p>
      {page < pages ? (
        <Link href={adresseComptes({ ...parametres, page: page + 1 })} rel="next" className={LIEN}>
          Page suivante
        </Link>
      ) : null}
    </nav>
  );
}
