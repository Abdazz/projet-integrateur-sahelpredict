import type { ReactNode } from "react";
import type { components } from "@/lib/api/types";
import { formatNombre } from "@/lib/format";
import { formatCouverture, libelleAvantage } from "@/lib/suivi";

export type Mesures = components["schemas"]["MesuresSuivi"];

export type LigneMesures = {
  cle: string;
  /** Mois, région ou céréale : en-tête de ligne. */
  titre: ReactNode;
  /** Colonne facultative (prévision archivée) : présente pour toutes les lignes ou pour aucune. */
  contexte?: ReactNode;
  /** Précision sous le nombre de cas (« dont 1 prix révisé »). */
  noteCas?: string | null;
  mesures: Mesures;
};

const MAE = (v: number | null) => (v === null ? "non mesuré" : formatNombre(v, 1));

function Cellule({ etiquette, children, numerique = false }: { etiquette: string; children: ReactNode; numerique?: boolean }) {
  return (
    <td className={`block px-4 py-1.5 lg:table-cell lg:px-3 lg:py-3 lg:align-top ${numerique ? "lg:text-right lg:tabular-nums" : ""}`}>
      <span className="block text-sm font-bold text-texte-doux lg:hidden">{etiquette}</span>
      {children}
    </td>
  );
}

/**
 * Mesures du suivi : tableau à partir de 1 024 px (dans son propre conteneur, jamais dans la page),
 * cartes en dessous. Couleurs neutres seulement : aucune couleur ne porte une donnée.
 * Erreurs en FCFA/kg ; l'avantage est dit en toutes lettres (qui fait mieux, de combien).
 */
export function TableMesures({
  legende,
  entete,
  enteteContexte,
  lignes,
}: {
  legende: string;
  entete: string;
  enteteContexte?: string;
  lignes: LigneMesures[];
}) {
  return (
    <div className="lg:overflow-x-auto lg:rounded-lg lg:border lg:border-bordure">
      <table className="block w-full border-collapse text-left text-sm lg:table">
        <caption className="sr-only">{legende}</caption>
        <thead className="sr-only lg:not-sr-only lg:table-header-group">
          <tr className="border-b border-bordure-forte">
            <th scope="col" className="px-3 py-2 font-bold">{entete}</th>
            {enteteContexte ? <th scope="col" className="px-3 py-2 font-bold">{enteteContexte}</th> : null}
            <th scope="col" className="px-3 py-2 text-right font-bold">Cas</th>
            <th scope="col" className="px-3 py-2 text-right font-bold">MAE du modèle (FCFA/kg)</th>
            <th scope="col" className="px-3 py-2 text-right font-bold">MAE de la référence (FCFA/kg)</th>
            <th scope="col" className="px-3 py-2 font-bold">Avantage</th>
            <th scope="col" className="px-3 py-2 text-right font-bold">Couverture de l&apos;intervalle à 80&nbsp;%</th>
            <th scope="col" className="px-3 py-2 text-right font-bold">Risques de hausse justes</th>
            <th scope="col" className="px-3 py-2 text-right font-bold">Risques de hausse manqués</th>
            <th scope="col" className="px-3 py-2 text-right font-bold">Fausses alertes</th>
          </tr>
        </thead>
        <tbody className="block lg:table-row-group">
          {lignes.map((l) => (
            <tr
              key={l.cle}
              className="mb-4 block rounded-lg border border-bordure bg-surface py-2 lg:mb-0 lg:table-row lg:rounded-none lg:border-0 lg:border-b lg:bg-transparent lg:py-0"
            >
              <th scope="row" className="block px-4 py-1.5 text-left font-bold lg:table-cell lg:px-3 lg:py-3 lg:align-top">
                <span className="block text-sm font-bold text-texte-doux lg:hidden">{entete}</span>
                {l.titre}
              </th>
              {enteteContexte ? <Cellule etiquette={enteteContexte}>{l.contexte}</Cellule> : null}
              <Cellule etiquette="Cas" numerique>
                {l.mesures.cas}
                {l.noteCas ? <span className="block text-sm text-texte-doux">{l.noteCas}</span> : null}
              </Cellule>
              <Cellule etiquette="MAE du modèle (FCFA/kg)" numerique>{MAE(l.mesures.mae_modele)}</Cellule>
              <Cellule etiquette="MAE de la référence (FCFA/kg)" numerique>{MAE(l.mesures.mae_reference)}</Cellule>
              <Cellule etiquette="Avantage">{libelleAvantage(l.mesures.avantage)}</Cellule>
              <Cellule etiquette="Couverture de l'intervalle à 80 %" numerique>
                {formatCouverture(l.mesures.couverture_pct)}
                {l.mesures.couverture_pct !== null ? (
                  <span className="block text-sm text-texte-doux">sur {l.mesures.cas_bornes}</span>
                ) : null}
              </Cellule>
              <Cellule etiquette="Risques de hausse justes" numerique>{l.mesures.alertes.justes}</Cellule>
              <Cellule etiquette="Risques de hausse manqués" numerique>{l.mesures.alertes.manquees}</Cellule>
              <Cellule etiquette="Fausses alertes" numerique>{l.mesures.alertes.fausses}</Cellule>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
