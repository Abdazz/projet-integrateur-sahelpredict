import { Star } from "lucide-react";
import Link from "next/link";
import type { components } from "@/lib/api/types";
import { compterRisquesSuivis, phraseRisquesSuivis } from "@/lib/favoris";

type Ligne = components["schemas"]["LignePrevision"];

const LIEN = "font-bold text-marque underline underline-offset-4";

/**
 * Carte « Vos marchés suivis » de l'accueil : nombre de risques de hausse de la réunion affichée sur les marchés
 * suivis (règle d'alerte de la plateforme, déjà appliquée par l'API) et lien vers la liste filtrée ; sinon, invitation
 * à suivre des marchés. Tant que la préférence est fausse, un lien mène à son réglage. L'étoile porte la couleur de
 * la marque (préférence de l'utilisateur, pas une donnée).
 */
export function CarteMarchesSuivis({
  lignes,
  suivis,
  notifications,
  hrefListe,
}: {
  lignes: Ligne[];
  /** Identifiants des marchés suivis. */
  suivis: readonly number[];
  /** Préférence « courriel à chaque publication » du compte. */
  notifications: boolean;
  /** Liste des prévisions filtrée sur les marchés suivis (`suivis=1`, réunion conservée). */
  hrefListe: string;
}) {
  const risques = compterRisquesSuivis(lignes, new Set(suivis));

  return (
    <section aria-labelledby="titre-marches-suivis" className="space-y-3 rounded-lg border border-bordure p-5">
      <h2 id="titre-marches-suivis" className="flex items-center gap-2 text-xl font-bold">
        <Star aria-hidden="true" className="size-5 shrink-0 fill-current text-marque" />
        Vos marchés suivis
      </h2>
      {suivis.length === 0 ? (
        <p className="text-base">Suivez des marchés depuis leur fiche pour les retrouver ici.</p>
      ) : (
        <>
          <p className="text-base">{phraseRisquesSuivis(risques, suivis.length)}</p>
          <p>
            <Link href={hrefListe} className={LIEN}>
              Voir vos marchés suivis dans la liste
            </Link>
          </p>
        </>
      )}
      {notifications ? null : (
        <p>
          <Link href="/compte#notifications" className={LIEN}>
            Recevoir un courriel à chaque publication
          </Link>
        </p>
      )}
    </section>
  );
}
