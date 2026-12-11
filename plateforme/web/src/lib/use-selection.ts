"use client";

import { useRef, useState } from "react";
import { apiClient } from "@/lib/api/client";
import type { components } from "@/lib/api/types";

type Ligne = components["schemas"]["LignePrevision"];
type CodeCereale = "mil" | "sorgho" | "mais";

/** Clé d'une ligne dans la sélection : un marché, une céréale. */
export const cleLigne = (l: Pick<Ligne, "market_id" | "cereale">) => `${l.market_id}-${l.cereale}`;

/**
 * Sélection « Ma sélection » d'une réunion, partagée par la liste et la fiche d'un marché :
 * bascule optimiste, retour en arrière annoncé si l'API refuse, une seule requête à la fois par ligne.
 */
export function useSelection(lignes: readonly Ligne[], moisReunion: string) {
  const [selection, setSelection] = useState<Record<string, boolean>>(() =>
    Object.fromEntries(lignes.map((l) => [cleLigne(l), l.selectionnee])),
  );
  const [occupees, setOccupees] = useState<Record<string, boolean>>({});
  const [erreur, setErreur] = useState<string | null>(null);
  const enCours = useRef(new Set<string>());

  async function basculer(l: Ligne) {
    const k = cleLigne(l);
    if (enCours.current.has(k)) return;
    const avant = selection[k] ?? false;
    enCours.current.add(k);
    setOccupees((o) => ({ ...o, [k]: true }));
    setErreur(null);
    setSelection((s) => ({ ...s, [k]: !avant }));
    const chemin = { params: { path: { mois_reunion: moisReunion, market_id: l.market_id, cereale: l.cereale as CodeCereale } } };
    let echec = false;
    try {
      const { response } = avant
        ? await apiClient.DELETE("/api/v1/selections/{mois_reunion}/{market_id}/{cereale}", chemin)
        : await apiClient.PUT("/api/v1/selections/{mois_reunion}/{market_id}/{cereale}", { ...chemin, body: { note: "" } });
      echec = !response.ok;
    } catch {
      echec = true;
    }
    if (echec) {
      setSelection((s) => ({ ...s, [k]: avant }));
      setErreur(
        `La sélection de ${l.marche} (${l.cereale_libelle}) n'a pas pu être enregistrée. Vérifiez votre connexion, puis réessayez.`,
      );
    }
    enCours.current.delete(k);
    setOccupees((o) => ({ ...o, [k]: false }));
  }

  return {
    cochee: (l: Ligne) => selection[cleLigne(l)] ?? false,
    occupee: (l: Ligne) => occupees[cleLigne(l)] ?? false,
    erreur,
    basculer,
  };
}
