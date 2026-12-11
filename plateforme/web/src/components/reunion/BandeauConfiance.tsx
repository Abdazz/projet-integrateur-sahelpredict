import { Info, TriangleAlert } from "lucide-react";
import Link from "next/link";
import type { components } from "@/lib/api/types";
import { formatNombre } from "@/lib/format";
import { cn } from "@/lib/utils";

type Etat = components["schemas"]["EtatSortie"];

/** Horizon auquel l'erreur du bandeau est mesurée (horizon principal du suivi). */
const HORIZON_SUIVI = 3;

const NBSP = "\u00a0";

/** « Risque de hausse : hausse prévue de plus de X % » : seuil effectif de la grandeur affichée. */
export function regleAlerte(seuil: number): string {
  return `Risque de hausse${NBSP}: hausse prévue de plus de ${formatNombre(seuil, 1)}${NBSP}%`;
}

const TITRES: Record<string, string> = {
  suivi_insuffisant: "Fiabilité en cours de mesure",
  modele: "Fiabilité du modèle",
  reference: "La règle de référence est affichée",
  donnees_trop_anciennes: "Données trop anciennes",
};

/**
 * Bandeau permanent de fiabilité. Le message vient de l'API et n'est jamais réécrit ;
 * seul le titre court et la mise en forme dépendent de l'état.
 * `reference` : l'ocre reste en bordure (jamais en texte sur fond clair) ; `donnees_trop_anciennes` : alerte.
 */
export function BandeauConfiance({ etat }: { etat: Etat }) {
  const ancien = etat.etat === "donnees_trop_anciennes";
  const reference = etat.etat === "reference";
  const titre =
    etat.etat === "modele" && etat.sous_surveillance
      ? "Modèle sous surveillance"
      : (TITRES[etat.etat] ?? "Fiabilité");
  // Aucune erreur affichée sans valeur mesurée : sinon, au démarrage du suivi, une phrase au futur.
  const note = ancien
    ? null
    : etat.erreur_modele_3m !== null
      ? `Erreur mesurée à un horizon de ${HORIZON_SUIVI} mois.`
      : etat.etat === "suivi_insuffisant"
        ? `La fiabilité sera mesurée à un horizon de ${HORIZON_SUIVI} mois.`
        : null;
  const Icone = ancien ? TriangleAlert : Info;

  return (
    <section
      role="status"
      aria-label="Fiabilité des prévisions"
      data-etat={etat.etat}
      className={cn(
        "flex gap-4 rounded-lg border border-l-[6px] bg-surface p-4 sm:p-5",
        ancien
          ? "border-bordure border-l-donnee-alerte"
          : reference
            ? "border-bordure border-l-ocre"
            : "border-bordure border-l-marque",
      )}
    >
      <Icone
        aria-hidden="true"
        className={cn("mt-0.5 size-6 shrink-0", ancien ? "text-donnee-alerte" : "text-marque")}
      />
      <div className="min-w-0 space-y-2">
        <p className="text-base font-bold">{titre}</p>
        <p className="text-base leading-7">{etat.message}</p>
        {etat.seuil_alerte_pct !== null ? (
          <p className="text-sm leading-6 text-texte-doux">
            {regleAlerte(etat.seuil_alerte_pct)}.
            {etat.methode_intervalle ? ` Intervalle à 80${NBSP}%${NBSP}: ${etat.methode_intervalle}.` : null}
          </p>
        ) : null}
        <p className="flex flex-wrap items-center gap-x-4 gap-y-1 text-sm text-texte-doux">
          {note ? <span>{note}</span> : null}
          <Link href="/methode#fiabilite" className="font-bold text-marque underline underline-offset-4">
            Comprendre la fiabilité
          </Link>
        </p>
      </div>
    </section>
  );
}
