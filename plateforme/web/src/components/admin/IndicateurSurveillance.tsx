import { BadgeNiveau } from "@/components/admin/BadgeNiveau";
import type { components } from "@/lib/api/types";

type Indicateur = components["schemas"]["IndicateurSortie"];

const NBSP = "\u00a0";

/**
 * Carte d'un indicateur de surveillance. Textes, valeur et statut viennent de l'API (valeur déjà typographiée,
 * jamais reformatée ici). Indisponible : aucune valeur chiffrée, la raison fournie par l'API est affichée en note.
 * Le statut est toujours un texte doublé d'une icône.
 */
export function IndicateurSurveillance({ indicateur: i }: { indicateur: Indicateur }) {
  const mesure = i.statut !== "indisponible";
  return (
    <article
      aria-labelledby={`indicateur-${i.code}`}
      data-statut={i.statut}
      className="min-w-0 space-y-3 rounded-lg border border-bordure bg-surface p-4 sm:p-5"
    >
      <div className="flex flex-wrap items-start justify-between gap-2">
        <h3 id={`indicateur-${i.code}`} className="text-lg font-bold">
          {i.nom}
        </h3>
        <BadgeNiveau niveau={i.statut} libelle={i.statut_libelle} />
      </div>
      {mesure ? (
        <p data-valeur className="text-2xl font-bold tabular-nums">
          {i.valeur_texte}
        </p>
      ) : (
        <p className="text-base text-texte-doux">{i.valeur_texte}</p>
      )}
      <dl className="space-y-2 text-base leading-7">
        <div>
          <dt className="text-sm font-bold text-texte-doux">Calcul</dt>
          <dd>{i.calcul}</dd>
        </div>
        <div>
          <dt className="text-sm font-bold text-texte-doux">Seuil{NBSP}d&apos;alerte</dt>
          <dd>{i.seuil}</dd>
        </div>
        <div>
          <dt className="text-sm font-bold text-texte-doux">Action si le seuil est franchi</dt>
          <dd>{i.action}</dd>
        </div>
      </dl>
    </article>
  );
}
