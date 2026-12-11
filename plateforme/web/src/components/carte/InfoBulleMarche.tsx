import Link from "next/link";
import { BadgeVariation } from "@/components/reunion/BadgeVariation";
import { DetailPrevision, EtiquetteReference } from "@/components/reunion/DetailPrevision";
import { formatNombre } from "@/lib/format";
import { aPrevision, capitaliser, type EntiteCarte } from "@/lib/carte";

/**
 * Contenu de l'info-bulle d'un marché : marché, céréale, dernier prix, prévision, variation.
 * Les mots de la prévision (intervalle, autre méthode) sont ceux de la liste « À surveiller ».
 * En mode « reference », la valeur montrée est la règle de référence : l'étiquette le dit.
 */
export function InfoBulleMarche({
  entite,
  libelleCereale,
  etat,
  href,
}: {
  entite: EntiteCarte;
  libelleCereale: string;
  etat: string;
  /** Fiche du marché : lien affiché seulement quand l'info-bulle est épinglée (toucher). */
  href?: string;
}) {
  const { marche, ligne } = entite;
  return (
    <div className="space-y-2">
      <div>
        <p className="text-base font-bold">
          {marche.nom}
          {etat === "reference" && aPrevision(entite) ? <EtiquetteReference className="ml-2" /> : null}
        </p>
        <p className="text-sm text-texte-doux">
          {marche.region_libelle} · {capitaliser(libelleCereale)}
        </p>
      </div>
      {ligne && aPrevision(entite) ? (
        <>
          <BadgeVariation variationPct={ligne.variation_pct} alerte={ligne.alerte} />
          <p className="text-sm">
            Dernier prix{" "}: {ligne.dernier_prix === null ? "non disponible" : `${formatNombre(ligne.dernier_prix, 0)} FCFA/kg`}
          </p>
          <p className="text-sm text-texte-doux">
            <DetailPrevision ligne={ligne} />
          </p>
        </>
      ) : (
        <>
          <p className="text-sm font-bold">pas de prévision</p>
          <p className="text-sm text-texte-doux">{ligne?.motif_absence ?? "Aucune ligne pour cette céréale."}</p>
        </>
      )}
      {href ? (
        <p>
          <Link href={href} className="text-sm font-bold text-marque underline underline-offset-4">
            Ouvrir la fiche du marché
          </Link>
        </p>
      ) : null}
    </div>
  );
}
