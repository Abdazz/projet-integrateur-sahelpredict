import Link from "next/link";

const LIEN =
  "inline-flex h-11 items-center rounded-lg border border-bordure-forte bg-fond px-4 text-base font-bold text-texte hover:bg-surface focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-marque";

/**
 * Pagination par liens : « Page 2 sur 7 », Précédent et Suivant seulement quand ils existent. Le nom accessible
 * commence par le texte visible et précise la page visée. `adresse` construit l'adresse d'une page.
 */
export function Pagination({
  nom,
  page,
  pages,
  adresse,
}: {
  nom: string;
  page: number;
  pages: number;
  adresse: (page: number) => string;
}) {
  const courante = Math.min(page, pages);
  return (
    <nav aria-label={nom} className="flex flex-wrap items-center gap-3">
      {courante > 1 ? (
        <Link href={adresse(courante - 1)} rel="prev" aria-label={`Précédent, page ${courante - 1}`} className={LIEN}>
          Précédent
        </Link>
      ) : null}
      <p className="text-base tabular-nums">
        Page {courante} sur {pages}
      </p>
      {courante < pages ? (
        <Link href={adresse(courante + 1)} rel="next" aria-label={`Suivant, page ${courante + 1}`} className={LIEN}>
          Suivant
        </Link>
      ) : null}
    </nav>
  );
}
