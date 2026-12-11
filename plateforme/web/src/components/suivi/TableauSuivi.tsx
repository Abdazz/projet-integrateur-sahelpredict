import type { components } from "@/lib/api/types";
import { formatDateHeure, formatMois } from "@/lib/format";
import { libellePrixRevises } from "@/lib/suivi";
import { TableMesures } from "./TableMesures";

type Mois = components["schemas"]["MoisSuiviSortie"];

/**
 * Un mois cible par ligne : la prévision archivée (origine, date d'archivage) et ses mesures.
 * « dont N prix révisés » : prix du mois corrigés depuis leur première arrivée (le suivi lit la valeur courante).
 */
export function TableauSuivi({ mois }: { mois: Mois[] }) {
  return (
    <TableMesures
      legende="Suivi mois par mois, du plus ancien au plus récent"
      entete="Mois cible"
      enteteContexte="Prévision archivée"
      lignes={mois.map((m) => ({
        cle: m.mois_cible,
        titre: formatMois(m.mois_cible),
        contexte: (
          <>
            <span className="block">Origine {formatMois(m.mois_origine)}</span>
            <span className="block text-texte-doux">archivée le {formatDateHeure(m.publiee_le)}</span>
          </>
        ),
        noteCas: libellePrixRevises(m.prix_revises),
        mesures: m,
      }))}
    />
  );
}
