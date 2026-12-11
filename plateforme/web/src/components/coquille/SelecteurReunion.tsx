"use client";

import { ChevronDown } from "lucide-react";
import { usePathname, useRouter, useSearchParams } from "next/navigation";
import { reunionValide, type OptionReunion } from "@/lib/reunion";

/**
 * Choix du mois de réunion : le mois en cours (s'il est servi par l'API) puis les mois de `GET /reunions` ; écrit `?reunion=AAAA-MM`
 * dans l'adresse (les autres paramètres sont conservés). Liste native : accessible et utilisable au clavier
 * et au toucher sans code supplémentaire.
 */
export function SelecteurReunion({
  options,
  parDefaut,
  className = "",
  etiquetteReduite = false,
  indisponible = false,
}: {
  options: OptionReunion[];
  parDefaut: string | null;
  className?: string;
  /** Étiquette « Réunion » visible seulement à partir de 1536 px (reste lue par les lecteurs d'écran). */
  etiquetteReduite?: boolean;
  /** Vrai si la liste des réunions n'a pas pu être chargée : sélecteur désactivé. */
  indisponible?: boolean;
  labelMasque?: boolean;
}) {
  const router = useRouter();
  const chemin = usePathname();
  const params = useSearchParams();
  const demande = params.get("reunion");
  const courant = reunionValide(demande) ? demande : parDefaut;
  const dansLaListe = courant !== null && options.some((o) => o.valeur === courant);

  function changer(valeur: string) {
    const suivant = new URLSearchParams(params.toString());
    suivant.set("reunion", valeur);
    router.push(`${chemin}?${suivant.toString()}`);
  }

  if (options.length === 0 && !indisponible) return null;

  return (
    <label className={`flex items-center gap-2 text-sm font-bold ${className}`}>
      <span className={`shrink-0 ${etiquetteReduite ? "max-2xl:sr-only" : ""}`}>Réunion</span>
      <span className="relative min-w-0 flex-1">
        <select
          value={dansLaListe ? courant : ""}
          disabled={indisponible}
          onChange={(e) => changer(e.target.value)}
          className="h-10 w-full min-w-0 cursor-pointer appearance-none rounded-lg border border-bordure-forte bg-fond py-0 pr-9 pl-3 text-sm font-normal text-texte"
        >
          {dansLaListe ? null : (
            <option value="" disabled>
              {indisponible ? "Service indisponible" : "Mois sans publication"}
            </option>
          )}
          {options.map((o) => (
            <option key={o.valeur} value={o.valeur}>
              {o.libelle}
            </option>
          ))}
        </select>
        <ChevronDown
          aria-hidden="true"
          className="pointer-events-none absolute top-1/2 right-3 size-4 -translate-y-1/2 text-texte-doux"
        />
      </span>
    </label>
  );
}
