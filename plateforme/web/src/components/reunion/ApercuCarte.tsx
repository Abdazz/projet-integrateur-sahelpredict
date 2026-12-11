import Link from "next/link";
import { CarteMarchesChargee } from "@/components/carte/CarteMarchesChargee";
import { capitaliser, cerealesDisponibles, entitesMarches, type Ligne, type Marche } from "@/lib/carte";

/**
 * Aperçu compact de la carte (accueil) : mil, sans interaction ; toute la carte mène à la carte complète.
 * Le lien du titre est l'accès au clavier ; le recouvrement est pour la souris et le toucher.
 */
export function ApercuCarte({
  href,
  lignes,
  marches,
  etat,
  reunion,
}: {
  href: string;
  lignes: Ligne[];
  marches: Marche[];
  etat: string;
  reunion: string | null;
}) {
  const cereales = cerealesDisponibles(lignes);
  const cereale = cereales[0];
  const entites = cereale ? entitesMarches(marches, lignes, cereale.code) : [];
  const risques = entites.filter((e) => e.alerte).length;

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
      {cereale && entites.length > 0 ? (
        <>
          <p className="px-5 pt-1 text-sm text-texte-doux">
            {capitaliser(cereale.libelle)}&nbsp;: {risques === 0 ? "aucun risque de hausse" : risques === 1 ? "1 risque de hausse" : `${risques} risques de hausse`}.
          </p>
          <div className="relative m-5 h-72 min-h-72">
            <CarteMarchesChargee
              entites={entites}
              libelleCereale={cereale.libelle}
              reunion={reunion}
              etat={etat}
              compacte
            />
            <Link href={href} tabIndex={-1} aria-hidden="true" className="absolute inset-0 z-10 rounded-lg" />
          </div>
        </>
      ) : (
        <p className="m-5 text-sm text-texte-doux">La carte n&apos;est pas disponible pour le moment.</p>
      )}
    </section>
  );
}
