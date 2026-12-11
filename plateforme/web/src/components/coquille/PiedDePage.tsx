import Link from "next/link";

/** Pied de page : attribution des données (obligatoire partout où des prix sont affichés) et liens légaux. */
export function PiedDePage({ avecMethode = true }: { avecMethode?: boolean }) {
  return (
    <footer className="mt-12 border-t border-bordure bg-surface">
      <div className="mx-auto flex w-full max-w-7xl flex-col gap-3 px-4 py-6 text-sm text-texte-doux sm:px-6 md:flex-row md:items-center md:justify-between">
        <p>Source : PAM, Burkina Faso - Food Prices (HDX), licence CC BY-IGO</p>
        <nav aria-label="Informations légales">
          <ul className="flex flex-wrap gap-x-5 gap-y-1">
            {avecMethode ? (
              <li>
                <Link href="/methode" className="underline underline-offset-4">
                  Méthode
                </Link>
              </li>
            ) : null}
            <li>
              <Link href="/mentions-legales" className="underline underline-offset-4">
                Mentions légales
              </Link>
            </li>
            <li>
              <Link href="/confidentialite" className="underline underline-offset-4">
                Confidentialité
              </Link>
            </li>
          </ul>
        </nav>
      </div>
    </footer>
  );
}
