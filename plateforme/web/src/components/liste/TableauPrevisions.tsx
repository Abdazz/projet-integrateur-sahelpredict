"use client";

import { ArrowDown, ArrowUp, ArrowUpDown, Download } from "lucide-react";
import { useSearchParams } from "next/navigation";
import { useCallback, useMemo, useRef, useState } from "react";
import { BadgeVariation } from "@/components/reunion/BadgeVariation";
import { EtiquetteReference } from "@/components/reunion/DetailPrevision";
import { apiClient } from "@/lib/api/client";
import type { components } from "@/lib/api/types";
import { formatNombre } from "@/lib/format";
import {
  filtrerEtTrier,
  lireParametres,
  PARAMETRES_DEFAUT,
  queryDepuisParametres,
  type ParametresListe,
  type Tri,
} from "@/lib/liste";
import { CaseSelection } from "./CaseSelection";
import { FiltresPrevisions } from "./FiltresPrevisions";
import { IndicateurQualite } from "./IndicateurQualite";

type Ligne = components["schemas"]["LignePrevision"];
type CodeCereale = "mil" | "sorgho" | "mais";

const prix = (n: number) => formatNombre(n, 0);
const cle = (l: Ligne) => `${l.market_id}-${l.cereale}`;

function intervalle(l: Ligne): string | null {
  return l.borne_basse !== null && l.borne_haute !== null ? `${prix(l.borne_basse)} à ${prix(l.borne_haute)}` : null;
}

function distinctes(lignes: readonly Ligne[], code: (l: Ligne) => string, libelle: (l: Ligne) => string) {
  const vues = new Map<string, string>();
  for (const l of lignes) if (!vues.has(code(l))) vues.set(code(l), libelle(l));
  return [...vues].map(([valeur, lib]) => ({ valeur, libelle: lib })).sort((a, b) => a.libelle.localeCompare(b.libelle, "fr"));
}

/** Ordre naturel de départ quand on clique un en-tête : l'intervalle le plus large et la plus forte hausse d'abord. */
const SENS_INITIAL: Record<Tri, "asc" | "desc"> = { priorite: "desc", variation: "desc", largeur: "desc", nom: "asc" };

function EnTeteTriable({
  tri,
  libelle,
  params,
  onTri,
  className = "",
}: {
  tri: Tri;
  libelle: string;
  params: ParametresListe;
  onTri: (tri: Tri) => void;
  className?: string;
}) {
  const actif = params.tri === tri;
  const Icone = !actif ? ArrowUpDown : params.sens === "asc" ? ArrowUp : ArrowDown;
  return (
    <th
      scope="col"
      aria-sort={actif ? (params.sens === "asc" ? "ascending" : "descending") : undefined}
      className={`px-3 py-2 font-bold ${className}`}
    >
      <button
        type="button"
        onClick={() => onTri(tri)}
        className="-mx-1 inline-flex cursor-pointer items-center gap-1 rounded px-1 py-0.5 text-left font-bold hover:bg-bordure/60 focus-visible:outline-2 focus-visible:outline-offset-1 focus-visible:outline-marque"
      >
        {libelle}
        <Icone aria-hidden="true" className={`size-3.5 shrink-0 ${actif ? "" : "text-texte-doux"}`} />
      </button>
    </th>
  );
}

/**
 * Liste complète des prévisions du mois : filtres, tri, recherche, sélection, export.
 * L'état de la liste (filtres, tri, recherche) vit dans l'adresse (`?region=...&tri=...`), écrite par
 * `history.replaceState` (partage App Router sans nouvel aller-retour serveur) ; `?reunion=` est conservé.
 * Sous 768 px, une carte par ligne remplace le tableau.
 */
export function TableauPrevisions({
  lignes,
  etat,
  moisReunion,
  reunion,
}: {
  lignes: Ligne[];
  etat: string;
  /** Mois de la réunion affichée (pour l'export et les sélections). */
  moisReunion: string;
  /** `?reunion=` demandé dans l'adresse, à conserver (null : réunion par défaut). */
  reunion: string | null;
}) {
  const searchParams = useSearchParams();
  const courant = searchParams.toString();
  const [params, setParams] = useState<ParametresListe>(() => lireParametres(new URLSearchParams(courant)));
  const [recherche, setRecherche] = useState(params.recherche);
  // Requêtes écrites par cette liste et pas encore revues par `useSearchParams` (qui suit avec un léger
  // retard) : une requête qui change sans en faire partie (lien, retour arrière) est relue ; les nôtres jamais.
  const [vue, setVue] = useState(courant);
  const [attendues, setAttendues] = useState<string[]>([]);
  if (courant !== vue) {
    setVue(courant);
    const rang = attendues.indexOf(courant);
    if (rang >= 0) {
      setAttendues(attendues.slice(rang + 1));
    } else {
      const relue = lireParametres(new URLSearchParams(courant));
      setParams(relue);
      setRecherche(relue.recherche);
      setAttendues([]);
    }
  }
  const [selection, setSelection] = useState<Record<string, boolean>>(() =>
    Object.fromEntries(lignes.map((l) => [cle(l), l.selectionnee])),
  );
  const [erreur, setErreur] = useState<string | null>(null);
  const enCours = useRef(new Set<string>());
  const [occupees, setOccupees] = useState<Record<string, boolean>>({});

  const ecrire = useCallback(
    (p: ParametresListe) => {
      const q = queryDepuisParametres(p, reunion);
      setAttendues((a) => [...a, q]);
      window.history.replaceState(null, "", q ? `?${q}` : window.location.pathname);
    },
    [reunion],
  );
  const modifier = (patch: Partial<ParametresListe>) => {
    const suivant = { ...params, ...patch };
    setParams(suivant);
    ecrire(suivant);
  };
  const changerRecherche = (valeur: string) => {
    setRecherche(valeur);
    modifier({ recherche: valeur });
  };
  const reinitialiser = () => {
    setRecherche("");
    setParams(PARAMETRES_DEFAUT);
    ecrire(PARAMETRES_DEFAUT);
  };
  const cliquerTri = (tri: Tri) =>
    modifier(
      params.tri === tri
        ? { sens: params.sens === "asc" ? "desc" : "asc" }
        : { tri, sens: SENS_INITIAL[tri] },
    );

  const regions = useMemo(() => distinctes(lignes, (l) => l.region, (l) => l.region_libelle), [lignes]);
  const cereales = useMemo(() => distinctes(lignes, (l) => l.cereale, (l) => l.cereale_libelle), [lignes]);
  const visibles = useMemo(() => filtrerEtTrier(lignes, params), [lignes, params]);
  const actifs =
    params.regions.length > 0 || params.cereales.length > 0 || params.alertesSeules || params.recherche.trim() !== "";
  const reference = etat === "reference";

  async function basculer(l: Ligne) {
    const k = cle(l);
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

  const caseDe = (l: Ligne) => (
    <CaseSelection
      marche={l.marche}
      cereale={l.cereale_libelle}
      cochee={selection[cle(l)] ?? false}
      occupee={occupees[cle(l)] ?? false}
      onBasculer={() => void basculer(l)}
    />
  );
  const selectionnee = (l: Ligne) => selection[cle(l)] ?? false;
  const n = visibles.length;

  return (
    <div className="space-y-5">
      <FiltresPrevisions
        params={params}
        regions={regions}
        cereales={cereales}
        recherche={recherche}
        onRecherche={changerRecherche}
        onChange={modifier}
        onReinitialiser={reinitialiser}
        actifs={actifs}
      />

      <div className="flex flex-wrap items-center justify-between gap-x-6 gap-y-2">
        <p role="status" aria-live="polite" className="text-base font-bold">
          {n} {n > 1 ? "prévisions affichées" : "prévision affichée"} sur {lignes.length}
        </p>
        <div className="flex flex-wrap items-center gap-x-4 gap-y-1">
          <p className="text-sm text-texte-doux">Export de toutes les prévisions du mois</p>
          <a
            href={`/api/v1/exports/${moisReunion}/liste.xlsx`}
            download
            className="inline-flex h-10 items-center gap-2 rounded-lg border border-bordure-forte bg-fond px-4 text-sm font-bold text-texte hover:bg-surface focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-marque"
          >
            <Download aria-hidden="true" className="size-4" />
            Exporter (Excel)
          </a>
        </div>
      </div>

      {erreur ? (
        <p role="alert" className="rounded-lg border border-bordure border-l-[6px] border-l-donnee-alerte bg-surface px-4 py-3 text-sm">
          {erreur}
        </p>
      ) : null}

      {n === 0 ? (
        <div className="rounded-lg border border-bordure bg-surface p-6 text-base">
          <p>Aucune prévision ne correspond à ces filtres.</p>
          <button
            type="button"
            onClick={reinitialiser}
            className="mt-2 cursor-pointer font-bold text-marque underline underline-offset-4 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-marque"
          >
            Réinitialiser les filtres
          </button>
        </div>
      ) : (
        <>
          {/* Tableau dès 768 px ; en dessous, une carte par ligne (mêmes informations, même case). */}
          <div className="hidden rounded-lg border border-bordure max-lg:overflow-x-auto md:block">
            <table className="w-full border-collapse text-left text-sm">
              <caption className="sr-only">
                Prévisions par marché et par céréale
                {reference ? ", règle de référence affichée" : ""}
              </caption>
              <thead>
                <tr className="border-b border-bordure bg-surface align-bottom">
                  <EnTeteTriable tri="nom" libelle="Marché" params={params} onTri={cliquerTri} />
                  <th scope="col" className="px-3 py-2 font-bold">Région</th>
                  <th scope="col" className="px-3 py-2 font-bold">Céréale</th>
                  <th scope="col" className="px-3 py-2 text-right font-bold">Dernier prix <span className="block text-xs font-normal text-texte-doux">FCFA/kg</span></th>
                  <th scope="col" className="px-3 py-2 text-right font-bold">Prévision <span className="block text-xs font-normal text-texte-doux">FCFA/kg</span></th>
                  <EnTeteTriable tri="largeur" libelle="Intervalle à 80 %" params={params} onTri={cliquerTri} />
                  <EnTeteTriable tri="variation" libelle="Variation" params={params} onTri={cliquerTri} />
                  <th scope="col" className="px-3 py-2 font-bold">Autre méthode</th>
                  <th scope="col" className="px-3 py-2 text-center font-bold">Qualité</th>
                  <th scope="col" className="px-3 py-2 text-center font-bold">Ma sélection</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-bordure">
                {visibles.map((l) => (
                  <tr key={cle(l)} className={selectionnee(l) ? "bg-marque/[0.07]" : "hover:bg-surface/60"}>
                    <th scope="row" className="px-3 py-2 font-bold">{l.marche}</th>
                    <td className="px-3 py-2">{l.region_libelle}</td>
                    <td className="px-3 py-2">{l.cereale_libelle}</td>
                    <td className="px-3 py-2 text-right tabular-nums">
                      {l.dernier_prix !== null ? prix(l.dernier_prix) : <span className="text-texte-doux">non disponible</span>}
                    </td>
                    {l.prevision === null ? (
                      <td colSpan={2} className="px-3 py-2 text-texte-doux">
                        {l.motif_absence ?? "Prévision indisponible"}
                      </td>
                    ) : (
                      <>
                        <td className="px-3 py-2 text-right font-bold tabular-nums">
                          {prix(l.prevision)}
                          {reference ? <EtiquetteReference className="mt-1 ml-0 block w-fit" /> : null}
                        </td>
                        <td className="px-3 py-2 whitespace-nowrap tabular-nums">
                          {intervalle(l) ?? <span className="text-texte-doux">non disponible</span>}
                        </td>
                      </>
                    )}
                    <td className="px-3 py-2">
                      <BadgeVariation variationPct={l.variation_pct} alerte={l.alerte} />
                    </td>
                    <td className="px-3 py-2 tabular-nums">
                      {l.reference !== null ? (
                        <>
                          {prix(l.reference)}
                          <span className="block text-xs text-texte-doux">{l.libelle_reference}</span>
                        </>
                      ) : (
                        <span className="text-texte-doux">non disponible</span>
                      )}
                    </td>
                    <td className="px-3 py-2 text-center">
                      <IndicateurQualite qualite={l.qualite} />
                    </td>
                    <td className="px-3 py-2 text-center">{caseDe(l)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          <ul aria-label="Prévisions par marché et par céréale" className="space-y-3 md:hidden">
            {visibles.map((l) => (
              <li
                key={cle(l)}
                className={`rounded-lg border border-bordure p-4 ${selectionnee(l) ? "bg-marque/[0.07]" : ""}`}
              >
                <div className="flex items-start justify-between gap-3">
                  <div className="min-w-0">
                    <p className="text-base font-bold">{l.marche}</p>
                    <p className="text-sm text-texte-doux">
                      {l.region_libelle}, {l.cereale_libelle}
                    </p>
                  </div>
                  <BadgeVariation variationPct={l.variation_pct} alerte={l.alerte} className="shrink-0" />
                </div>
                <dl className="mt-3 grid grid-cols-2 gap-x-4 gap-y-2 text-sm">
                  <div>
                    <dt className="text-texte-doux">Dernier prix</dt>
                    <dd className="font-bold tabular-nums">
                      {l.dernier_prix !== null ? `${prix(l.dernier_prix)} FCFA/kg` : "non disponible"}
                    </dd>
                  </div>
                  <div>
                    <dt className="text-texte-doux">Prévision</dt>
                    <dd className="font-bold tabular-nums">
                      {l.prevision !== null ? `${prix(l.prevision)} FCFA/kg` : (l.motif_absence ?? "indisponible")}
                      {reference && l.prevision !== null ? <EtiquetteReference className="mt-1 ml-0 block w-fit" /> : null}
                    </dd>
                  </div>
                  <div>
                    <dt className="text-texte-doux">Intervalle à 80 %</dt>
                    <dd className="tabular-nums">{intervalle(l) ?? "non disponible"}</dd>
                  </div>
                  <div>
                    <dt className="text-texte-doux">Autre méthode</dt>
                    <dd className="tabular-nums">
                      {l.reference !== null ? `${prix(l.reference)} (${l.libelle_reference})` : "non disponible"}
                    </dd>
                  </div>
                </dl>
                <div className="mt-3 flex items-center justify-between gap-3 border-t border-bordure pt-3">
                  <span className="flex items-center gap-1 text-sm text-texte-doux">
                    <IndicateurQualite qualite={l.qualite} className="-ml-2" />
                  </span>
                  <label className="flex min-h-11 cursor-pointer items-center gap-2 text-sm font-bold">
                    {caseDe(l)}
                    Ma sélection
                  </label>
                </div>
              </li>
            ))}
          </ul>
        </>
      )}
    </div>
  );
}
