"use client";

import { useEffect, useMemo, useRef, useState } from "react";
import { Bar, CartesianGrid, ComposedChart, Line, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import type { components } from "@/lib/api/types";
import { formatMois, formatNombre } from "@/lib/format";
import { usePalette, type Palette } from "@/lib/use-palette";
import {
  assemblerSerie,
  graduationsPrix,
  libelleRepere,
  moisCourt,
  reperesAxe,
  resumeSerie,
  type Fenetre,
  type PointGraphique,
} from "@/lib/serie";

type Point = components["schemas"]["PointSerie"];
type Ligne = components["schemas"]["LignePrevision"];

const prix = (n: number) => `${formatNombre(n, 0)} FCFA/kg`;
const SEUIL_ETROIT = 520;

type Donnee = PointGraphique & { bande: [number, number] | null };

/** Information d'un mois : prix, repères de qualité, prévision, intervalle et autre méthode. */
function InfoBulle({
  active,
  payload,
  libelleReference,
  reference,
}: {
  active?: boolean;
  payload?: readonly { payload: Donnee }[];
  libelleReference: string;
  reference: boolean;
}) {
  const p = active ? payload?.[0]?.payload : undefined;
  if (!p) return null;
  return (
    <div className="max-w-60 rounded-md border border-bordure-forte bg-fond px-3 py-2 text-sm text-texte shadow-md">
      <p className="font-bold">{formatMois(p.mois)}</p>
      {p.prix !== null ? (
        <p className="tabular-nums">
          Prix observé : <span className="font-bold">{prix(p.prix)}</span>
        </p>
      ) : p.prevision === null && p.reference === null ? (
        <p className="text-texte-doux">Pas de prix relevé</p>
      ) : null}
      {p.fige ? <p className="text-texte-doux">Valeur figée (même prix répété 4 mois ou plus)</p> : null}
      {p.suspect ? <p className="text-texte-doux">Variation suspecte, conservée</p> : null}
      {p.prevision !== null ? (
        <p className="tabular-nums">
          {reference ? "Règle de référence" : "Prévision"} : <span className="font-bold">{prix(p.prevision)}</span>
        </p>
      ) : null}
      {p.bas !== null && p.haut !== null ? (
        <p className="tabular-nums text-texte-doux">
          Intervalle à 80 % : {formatNombre(p.bas, 0)} à {formatNombre(p.haut, 0)}
        </p>
      ) : null}
      {p.reference !== null ? (
        <p className="tabular-nums text-texte-doux">
          Autre méthode ({libelleReference}) : {prix(p.reference)}
        </p>
      ) : null}
    </div>
  );
}

/** Marque d'un prix figé (cercle creux) ou suspect (carré creux) sur la courbe. */
function pointCourbe(c: Palette) {
  return function Marque(props: { cx?: number; cy?: number; payload?: Donnee; index?: number }) {
    const { cx, cy, payload, index } = props;
    if (cx === undefined || cy === undefined || !payload || payload.prix === null) return <g key={index} />;
    if (payload.suspect) {
      return <rect key={index} x={cx - 4} y={cy - 4} width={8} height={8} fill={c.fond} stroke={c.marque} strokeWidth={2} />;
    }
    if (payload.fige) {
      return <circle key={index} cx={cx} cy={cy} r={4} fill={c.fond} stroke={c.marque} strokeWidth={2} />;
    }
    return <g key={index} />;
  };
}

function pointPrevision(c: Palette) {
  return function Marque(props: { cx?: number; cy?: number; payload?: Donnee; index?: number }) {
    const { cx, cy, payload, index } = props;
    if (cx === undefined || cy === undefined || !payload || payload.prevision === null) return <g key={index} />;
    return <circle key={index} cx={cx} cy={cy} r={7} fill={c.ocre} stroke={c.texte} strokeWidth={2} />;
  };
}

function pointReference(c: Palette) {
  return function Marque(props: { cx?: number; cy?: number; payload?: Donnee; index?: number }) {
    const { cx, cy, payload, index } = props;
    if (cx === undefined || cy === undefined || !payload || payload.reference === null) return <g key={index} />;
    return (
      <rect
        key={index}
        x={cx + 11 - 5}
        y={cy - 5}
        width={10}
        height={10}
        transform={`rotate(45 ${cx + 11} ${cy})`}
        fill={c["donnee-stable"]}
        stroke={c.texte}
        strokeWidth={2}
      />
    );
  };
}

function Legende({ donnees, ligne, reference }: { donnees: Donnee[]; ligne: Ligne | undefined; reference: boolean }) {
  const figes = donnees.some((d) => d.fige);
  const suspects = donnees.some((d) => d.suspect);
  const prevu = donnees.some((d) => d.prevision !== null);
  const bande = donnees.some((d) => d.bande !== null);
  const autre = donnees.some((d) => d.reference !== null);
  const item = "flex items-center gap-2";
  const svg = "size-4 shrink-0";
  return (
    <ul aria-label="Légende du graphique" className="mt-3 flex flex-wrap gap-x-5 gap-y-1.5 text-sm text-texte-doux">
      <li className={item}>
        <svg aria-hidden="true" viewBox="0 0 24 16" className="h-4 w-6 shrink-0">
          <line x1="1" y1="8" x2="23" y2="8" stroke="var(--marque)" strokeWidth="2" />
        </svg>
        Prix observé
      </li>
      {figes ? (
        <li className={item}>
          <svg aria-hidden="true" viewBox="0 0 16 16" className={svg}>
            <circle cx="8" cy="8" r="4" fill="var(--fond)" stroke="var(--marque)" strokeWidth="2" />
          </svg>
          Valeur figée (même prix répété 4 mois ou plus)
        </li>
      ) : null}
      {suspects ? (
        <li className={item}>
          <svg aria-hidden="true" viewBox="0 0 16 16" className={svg}>
            <rect x="4" y="4" width="8" height="8" fill="var(--fond)" stroke="var(--marque)" strokeWidth="2" />
          </svg>
          Variation suspecte, conservée
        </li>
      ) : null}
      {prevu ? (
        <li className={item}>
          <svg aria-hidden="true" viewBox="0 0 16 16" className={svg}>
            <circle cx="8" cy="8" r="6" fill="var(--ocre)" stroke="var(--texte)" strokeWidth="2" />
          </svg>
          {reference ? "Règle de référence affichée" : "Prévision"}
        </li>
      ) : null}
      {bande ? (
        <li className={item}>
          <svg aria-hidden="true" viewBox="0 0 16 16" className={svg}>
            <rect x="4" y="1" width="8" height="14" rx="2" fill="var(--marque)" fillOpacity="0.3" />
          </svg>
          Intervalle à 80 %
        </li>
      ) : null}
      {autre ? (
        <li className={item}>
          <svg aria-hidden="true" viewBox="0 0 16 16" className={svg}>
            <rect x="3.5" y="3.5" width="9" height="9" transform="rotate(45 8 8)" fill="var(--donnee-stable)" stroke="var(--texte)" strokeWidth="2" />
          </svg>
          Autre méthode{ligne ? ` (${ligne.libelle_reference})` : ""}
        </li>
      ) : null}
    </ul>
  );
}

/**
 * Prix de détail d'une céréale sur un marché, avec la prévision et son intervalle à 80 % au mois cible.
 * Les trous restent vides. Le graphique est doublé d'un résumé en texte et d'un tableau des données.
 */
export function GraphiqueSerie({
  points,
  ligne,
  cereale,
  marche,
  reference,
}: {
  points: Point[];
  ligne: Ligne | undefined;
  cereale: string;
  marche: string;
  /** Mode « reference » : la valeur prévue est la règle de référence. */
  reference: boolean;
}) {
  const [fenetre, setFenetre] = useState<Fenetre>("24m");
  const couleurs = usePalette();
  const [largeur, setLargeur] = useState(900);
  const conteneur = useRef<HTMLDivElement>(null);
  useEffect(() => {
    const el = conteneur.current;
    if (!el) return;
    const obs = new ResizeObserver(() => setLargeur(el.clientWidth));
    setLargeur(el.clientWidth);
    obs.observe(el);
    return () => obs.disconnect();
  }, []);
  const etroit = largeur < SEUIL_ETROIT;

  const donnees = useMemo<Donnee[]>(
    () => assemblerSerie(points, ligne, fenetre).map((d) => ({ ...d, bande: d.bas !== null && d.haut !== null ? [d.bas, d.haut] : null })),
    [points, ligne, fenetre],
  );
  const resume = useMemo(() => resumeSerie(donnees, cereale, marche), [donnees, cereale, marche]);
  const reperes = useMemo(() => reperesAxe(donnees.map((d) => d.mois), fenetre, etroit), [donnees, fenetre, etroit]);

  const reperesY = useMemo(() => {
    const valeurs = donnees.flatMap((d) => [d.prix, d.prevision, d.bas, d.haut, d.reference]).filter((v): v is number => v !== null);
    return graduationsPrix(valeurs, etroit ? 4 : 6);
  }, [donnees, etroit]);

  const prevu = ligne?.prevision != null;
  const bouton = (valeur: Fenetre, libelle: string) => (
    <button
      type="button"
      aria-pressed={fenetre === valeur}
      onClick={() => setFenetre(valeur)}
      className={`h-10 cursor-pointer px-4 text-sm font-bold focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-marque ${
        fenetre === valeur ? "bg-marque text-primary-foreground" : "bg-fond text-texte hover:bg-surface"
      }`}
    >
      {libelle}
    </button>
  );

  return (
    <div>
      <div className="flex flex-wrap items-center justify-between gap-3">
        <p className="text-sm text-texte-doux">Prix de détail, FCFA/kg</p>
        <div role="group" aria-label="Période affichée" className="inline-flex divide-x divide-bordure-forte overflow-hidden rounded-lg border border-bordure-forte">
          {bouton("24m", "24 derniers mois")}
          {bouton("tout", "Depuis 2015")}
        </div>
      </div>

      <div ref={conteneur} role="img" aria-label={resume} className="mt-2 h-72 w-full md:h-96">
        <ResponsiveContainer width="100%" height="100%">
          <ComposedChart data={donnees} margin={{ top: 12, right: etroit ? 18 : 24, bottom: 4, left: 0 }} accessibilityLayer={false}>
            <CartesianGrid vertical={false} stroke={couleurs.bordure} />
            <XAxis
              dataKey="mois"
              ticks={reperes}
              tickFormatter={(m: string) => libelleRepere(m, fenetre, etroit)}
              tick={{ fill: couleurs["texte-doux"], fontSize: 12 }}
              stroke={couleurs["bordure-forte"]}
              tickLine={false}
              interval={0}
            />
            <YAxis
              domain={[reperesY[0], reperesY[reperesY.length - 1]]}
              ticks={reperesY}
              width={44}
              tick={{ fill: couleurs["texte-doux"], fontSize: 12 }}
              tickFormatter={(v: number) => formatNombre(v, 0)}
              stroke={couleurs["bordure-forte"]}
              tickLine={false}
              axisLine={false}
            />
            <Tooltip
              cursor={{ stroke: couleurs["bordure-forte"], strokeWidth: 1 }}
              isAnimationActive={false}
              content={(p) => (
                <InfoBulle
                  active={p.active}
                  payload={p.payload as unknown as readonly { payload: Donnee }[]}
                  libelleReference={ligne?.libelle_reference ?? ""}
                  reference={reference}
                />
              )}
            />
            <Bar dataKey="bande" barSize={14} fill={couleurs.marque} fillOpacity={0.3} radius={3} isAnimationActive={false} legendType="none" />
            <Line
              dataKey="prix"
              type="linear"
              stroke={couleurs.marque}
              strokeWidth={2}
              connectNulls={false}
              dot={pointCourbe(couleurs)}
              activeDot={{ r: 4, fill: couleurs.marque, stroke: couleurs.fond, strokeWidth: 2 }}
              isAnimationActive={false}
            />
            <Line dataKey="reference" stroke="none" dot={pointReference(couleurs)} activeDot={false} isAnimationActive={false} legendType="none" />
            <Line dataKey="prevision" stroke="none" dot={pointPrevision(couleurs)} activeDot={false} isAnimationActive={false} legendType="none" />
          </ComposedChart>
        </ResponsiveContainer>
      </div>

      <Legende donnees={donnees} ligne={ligne} reference={reference} />
      {!prevu && ligne ? <p className="mt-2 text-sm text-texte-doux">{ligne.motif_absence ?? "Pas de prévision pour ce mois."}</p> : null}

      <details className="mt-4 rounded-lg border border-bordure">
        <summary className="cursor-pointer rounded-lg px-4 py-3 text-sm font-bold focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-marque">
          Voir les données du graphique en tableau
        </summary>
        <div tabIndex={0} role="region" aria-label="Tableau des données du graphique" className="max-h-80 overflow-auto border-t border-bordure focus-visible:outline-2 focus-visible:outline-offset-[-2px] focus-visible:outline-marque">
          <table className="w-full border-collapse text-left text-sm">
            <caption className="sr-only">
              Prix de détail du {cereale} à {marche}, FCFA/kg
            </caption>
            <thead className="sticky top-0 bg-surface">
              <tr>
                <th scope="col" className="px-4 py-2 font-bold">Mois</th>
                <th scope="col" className="px-4 py-2 text-right font-bold">Prix</th>
                <th scope="col" className="px-4 py-2 text-right font-bold">{reference ? "Règle de référence" : "Prévision"}</th>
                <th scope="col" className="px-4 py-2 font-bold">Remarque</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-bordure">
              {[...donnees].reverse().map((d) => (
                <tr key={d.mois}>
                  <th scope="row" className="px-4 py-1.5 font-normal">{moisCourt(d.mois)}</th>
                  <td className="px-4 py-1.5 text-right tabular-nums">{d.prix !== null ? formatNombre(d.prix, 0) : "non relevé"}</td>
                  <td className="px-4 py-1.5 text-right tabular-nums">
                    {d.prevision !== null ? (
                      <>
                        {formatNombre(d.prevision, 0)}
                        {d.bas !== null && d.haut !== null ? (
                          <span className="block text-xs text-texte-doux">
                            intervalle {formatNombre(d.bas, 0)} à {formatNombre(d.haut, 0)}
                          </span>
                        ) : null}
                      </>
                    ) : (
                      ""
                    )}
                  </td>
                  <td className="px-4 py-1.5 text-texte-doux">{[d.fige ? "valeur figée" : "", d.suspect ? "variation suspecte" : ""].filter(Boolean).join(", ")}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </details>
    </div>
  );
}
