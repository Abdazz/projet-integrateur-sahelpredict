import Link from "next/link";

/**
 * Emplacement de l'aperçu de la carte. Tâche 15 : ce composant sera remplacé par la carte des marchés
 * (même nom, mêmes propriétés) ; seul le cadre et le lien « Ouvrir la carte » sont définitifs.
 */
export function ApercuCarte({ href, marches }: { href: string; marches: number }) {
  return (
    <section
      aria-labelledby="titre-carte"
      className="flex flex-col self-start rounded-lg border border-bordure bg-surface"
    >
      <div className="flex items-center justify-between gap-3 px-5 pt-5">
        <h2 id="titre-carte" className="text-lg font-bold">
          Carte des marchés
        </h2>
        <Link href={href} className="text-sm font-bold text-marque underline underline-offset-4">
          Ouvrir la carte
        </Link>
      </div>
      <div
        data-emplacement="apercu-carte"
        className="m-5 flex min-h-64 flex-1 items-center justify-center rounded-md border border-dashed border-bordure-forte px-4 text-center text-sm text-texte-doux"
      >
        {marches} marchés colorés selon la variation prévue : la carte s&apos;ouvre en plein écran.
      </div>
    </section>
  );
}
