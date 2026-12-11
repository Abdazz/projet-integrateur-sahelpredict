import Link from "next/link";

/** Marché inconnu ou non couvert (par exemple un marché écarté faute de données fiables). */
export default function MarcheIntrouvable() {
  return (
    <div role="alert" className="max-w-2xl space-y-3 rounded-lg border border-bordure border-l-[6px] border-l-donnee-alerte bg-surface p-5">
      <h1 className="text-2xl font-bold">Marché introuvable</h1>
      <p className="text-base leading-7">
        Ce marché n&apos;existe pas ou n&apos;est pas couvert par les prévisions : certains marchés sont écartés quand
        leurs prix sont trop incomplets ou trop souvent figés. Choisissez un marché dans la liste.
      </p>
      <p>
        <Link href="/marches" className="font-bold text-marque underline underline-offset-4">
          Voir la liste des prévisions
        </Link>
      </p>
    </div>
  );
}
