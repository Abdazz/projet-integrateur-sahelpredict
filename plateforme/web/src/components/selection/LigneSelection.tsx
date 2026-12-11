"use client";

import { LoaderCircle, Trash2 } from "lucide-react";
import Link from "next/link";
import { useId, useRef, useState } from "react";
import { BadgeVariation } from "@/components/reunion/BadgeVariation";
import { DetailPrevision, EtiquetteReference } from "@/components/reunion/DetailPrevision";
import type { components } from "@/lib/api/types";

type Ligne = components["schemas"]["LignePrevision"];

export const LONGUEUR_MAX_NOTE = 500;

type Etat = { type: "repos" } | { type: "envoi" } | { type: "ok" } | { type: "erreur"; message: string };

/**
 * Une ligne de « Ma sélection » : marché, céréale, prévision du mois (si elle existe), note libre
 * enregistrée à la sortie du champ et bouton de retrait. `enregistrer` rejette avec un message
 * lisible en cas d'échec : le texte saisi est alors conservé.
 */
export function LigneSelection({
  marche,
  regionLibelle,
  cereale,
  ligne,
  noteInitiale,
  enregistrer,
  onRetirer,
  retraitEnCours = false,
  hrefMarche,
  modeReference = false,
}: {
  marche: string;
  regionLibelle: string;
  cereale: string;
  ligne: Ligne | null;
  noteInitiale: string;
  enregistrer: (note: string) => Promise<void>;
  onRetirer: () => void;
  retraitEnCours?: boolean;
  hrefMarche?: string;
  /** Vrai quand la valeur affichée est la règle de référence (état « reference » du bandeau). */
  modeReference?: boolean;
}) {
  const id = useId();
  const [note, setNote] = useState(noteInitiale);
  const [etat, setEtat] = useState<Etat>({ type: "repos" });
  const derniere = useRef(noteInitiale);
  const trop = note.length > LONGUEUR_MAX_NOTE;
  const idAide = `${id}-aide`;
  const idErreur = `${id}-erreur`;

  async function surSortie() {
    if (trop || note === derniere.current) return;
    const aEnregistrer = note;
    setEtat({ type: "envoi" });
    try {
      await enregistrer(aEnregistrer);
      derniere.current = aEnregistrer;
      setEtat({ type: "ok" });
    } catch (e) {
      setEtat({
        type: "erreur",
        message: e instanceof Error && e.message ? e.message : "La note n'a pas pu être enregistrée.",
      });
    }
  }

  const erreurLongueur = trop ? `La note doit comporter au plus ${LONGUEUR_MAX_NOTE} caractères.` : null;
  const erreur = erreurLongueur ?? (etat.type === "erreur" ? etat.message : null);

  return (
    <li className="space-y-3 rounded-lg border border-bordure bg-surface p-4 sm:p-5">
      <div className="flex flex-wrap items-start justify-between gap-x-4 gap-y-2">
        <div className="min-w-0">
          <h3 className="text-lg leading-snug font-bold">
            {hrefMarche ? (
              <Link href={hrefMarche} className="text-marque underline underline-offset-4">
                {marche}
              </Link>
            ) : (
              marche
            )}
            <span className="font-normal"> : {cereale}</span>
          </h3>
          <p className="text-sm text-texte-doux">{regionLibelle}</p>
        </div>
        {ligne ? (
          <BadgeVariation variationPct={ligne.variation_pct} alerte={ligne.alerte} />
        ) : null}
      </div>

      {ligne ? (
        <p className="text-sm leading-6">
          <DetailPrevision ligne={ligne} />
          {modeReference && ligne.prevision !== null ? <EtiquetteReference className="ml-2" /> : null}
        </p>
      ) : (
        <p className="text-sm text-texte-doux">Pas de prévision publiée pour ce mois.</p>
      )}

      <div className="space-y-1.5">
        <label htmlFor={`${id}-note`} className="block text-sm font-bold">
          Note pour {marche}, {cereale}
        </label>
        <textarea
          id={`${id}-note`}
          value={note}
          rows={2}
          onChange={(e) => {
            setNote(e.target.value);
            if (etat.type !== "envoi") setEtat({ type: "repos" });
          }}
          onBlur={() => void surSortie()}
          aria-invalid={erreur ? true : undefined}
          aria-describedby={[idAide, erreur ? idErreur : null].filter(Boolean).join(" ")}
          className={`block min-h-20 w-full resize-y rounded-lg border bg-fond px-3 py-2 text-base leading-6 text-texte focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-marque ${
            erreur ? "border-donnee-alerte" : "border-bordure-forte"
          }`}
        />
        <div className="flex flex-wrap items-center justify-between gap-x-4 gap-y-1 text-sm">
          <p id={idAide} className={trop ? "font-bold text-donnee-alerte" : "text-texte-doux"}>
            {note.length}&nbsp;/&nbsp;{LONGUEUR_MAX_NOTE} caractères · enregistrée en quittant le champ
          </p>
          <p role="status" aria-live="polite" className="min-h-5 text-texte-doux">
            {etat.type === "envoi" ? "Enregistrement…" : etat.type === "ok" ? "Enregistré" : ""}
          </p>
        </div>
        {erreur ? (
          <p id={idErreur} role="alert" className="text-sm font-medium text-donnee-alerte">
            {erreur}
          </p>
        ) : null}
      </div>

      <div className="flex justify-end">
        <button
          type="button"
          onClick={onRetirer}
          disabled={retraitEnCours}
          aria-label={`Retirer ${marche}, ${cereale}, de ma sélection`}
          className="inline-flex h-10 items-center gap-2 rounded-lg border border-bordure-forte bg-fond px-3 text-sm font-bold text-texte hover:bg-surface focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-marque disabled:opacity-60"
        >
          {retraitEnCours ? (
            <LoaderCircle aria-hidden="true" className="size-4 animate-spin" />
          ) : (
            <Trash2 aria-hidden="true" className="size-4" />
          )}
          Retirer
        </button>
      </div>
    </li>
  );
}
