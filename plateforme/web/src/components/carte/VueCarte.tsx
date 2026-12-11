"use client";

import { useId, useMemo, useState } from "react";
import { cerealesDisponibles, entitesMarches, nombreRisques, type Ligne, type Marche } from "@/lib/carte";
import { CarteMarchesChargee } from "./CarteMarchesChargee";
import { ListeMarches } from "./ListeMarches";
import { MarqueurLegende } from "./MarqueurLegende";

/** Légende : chaque pastille est le dessin exact du marqueur de la carte (voir `MarqueurLegende`). */
function Legende() {
  return (
    <ul aria-label="Légende" className="flex flex-wrap items-center gap-x-5 gap-y-2 text-sm">
      <li className="flex items-center gap-2">
        <MarqueurLegende classe="hausse" sens="haut" /> hausse prévue
      </li>
      <li className="flex items-center gap-2">
        <MarqueurLegende classe="baisse" sens="bas" /> baisse prévue
      </li>
      <li className="flex items-center gap-2">
        <MarqueurLegende classe="stable" sens="stable" /> stable (de -2{"\u00a0"}% à +2{"\u00a0"}%)
      </li>
      <li className="flex items-center gap-2">
        <MarqueurLegende classe="alerte" sens="haut" /> risque de hausse
      </li>
      <li className="flex items-center gap-2">
        <MarqueurLegende classe="aucune" /> pas de prévision
      </li>
    </ul>
  );
}

/**
 * Page « Carte » : sélecteur de céréale, carte, légende, mentions et liste équivalente.
 * Les lignes viennent de la réunion choisie (`GET /reunions/{mois}`), les coordonnées de `GET /marches`.
 */
export function VueCarte({
  lignes,
  marches,
  etat,
  reunion,
}: {
  lignes: Ligne[];
  marches: Marche[];
  etat: string;
  reunion: string | null;
}) {
  const id = useId();
  const cereales = useMemo(() => cerealesDisponibles(lignes), [lignes]);
  const [choix, setChoix] = useState(cereales[0]?.code ?? "mil");
  const [liste, setListe] = useState(false);
  const cereale = cereales.find((c) => c.code === choix) ?? cereales[0];
  const entites = useMemo(() => entitesMarches(marches, lignes, cereale?.code ?? ""), [marches, lignes, cereale]);
  const risques = nombreRisques(entites);

  if (!cereale || entites.length === 0) {
    return <p className="text-base">La carte n&apos;est pas disponible pour le moment : aucune prévision à afficher.</p>;
  }

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-x-6 gap-y-3">
        <fieldset className="flex flex-wrap items-center gap-3">
          <legend className="sr-only">Céréale affichée</legend>
          <span aria-hidden="true" className="text-sm font-bold">
            Céréale
          </span>
          <div className="flex gap-2">
            {cereales.map((c) => (
              <div key={c.code}>
                <input
                  type="radio"
                  id={`${id}-${c.code}`}
                  name={`${id}-cereale`}
                  value={c.code}
                  checked={c.code === cereale.code}
                  onChange={() => setChoix(c.code)}
                  className="peer sr-only"
                />
                <label
                  htmlFor={`${id}-${c.code}`}
                  className="inline-flex min-h-11 cursor-pointer items-center rounded-md border border-bordure-forte px-4 text-sm font-bold peer-checked:border-marque peer-checked:bg-marque peer-checked:text-primary-foreground peer-focus-visible:outline-2 peer-focus-visible:outline-offset-2 peer-focus-visible:outline-marque hover:bg-surface peer-checked:hover:bg-marque"
                >
                  {c.libelle}
                </label>
              </div>
            ))}
          </div>
        </fieldset>
        <button
          type="button"
          aria-expanded={liste}
          aria-controls={`${id}-liste`}
          onClick={() => setListe((v) => !v)}
          className="inline-flex min-h-11 items-center rounded-md border border-bordure-forte px-4 text-sm font-bold text-marque hover:bg-surface"
        >
          {liste ? "Masquer la liste" : "Afficher la liste"}
        </button>
      </div>

      <p aria-live="polite" className="text-base first-letter:uppercase">
        {cereale.libelle}
        {" "}: {risques === 0 ? "aucun risque de hausse" : risques === 1 ? "1 risque de hausse" : `${risques} risques de hausse`} sur{" "}
        {entites.length} marchés.
      </p>

      <div className="h-[21rem] sm:h-[62dvh] sm:min-h-[26rem] lg:h-[70dvh]">
        <CarteMarchesChargee
          entites={entites}
          libelleCereale={cereale.libelle}
          reunion={reunion}
          etat={etat}
          onIndisponible={() => setListe(true)}
        />
      </div>

      <Legende />

      <p className="max-w-3xl text-sm text-texte-doux">
        Région du Sahel non couverte{" "}: aucune donnée fiable (prix figés à Dori). Le sens (▲ ▼ ●) et le
        pourcentage figurent dans l&apos;info-bulle de chaque marché et dans la liste.
      </p>
      <p className="text-xs text-texte-doux">
        Limites{" "}: COD-AB (OCHA), CC BY-IGO · Prix{" "}: PAM, CC BY-IGO
      </p>

      <div id={`${id}-liste`}>
        {liste ? (
          <ListeMarches entites={entites} libelleCereale={cereale.libelle} reunion={reunion} etat={etat} />
        ) : null}
      </div>
    </div>
  );
}
