"use client";

import { Download } from "lucide-react";
import { useId, type KeyboardEvent } from "react";

/** Un format proposé : adresse de l'API, libellé visible court, début du nom accessible (placé devant le libellé). */
export type FormatExport = { href: string; libelle: string; prefixe: string };

const LIEN_EXPORT =
  "inline-flex h-11 items-center rounded-lg border border-bordure-forte bg-fond px-4 text-sm font-bold text-texte hover:bg-surface focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-marque";

/** Liste des prévisions du mois : Excel, CSV, PDF. */
export function formatsListe(moisReunion: string): FormatExport[] {
  const base = `/api/v1/exports/${moisReunion}`;
  return [
    { href: `${base}/liste.xlsx`, libelle: "Excel", prefixe: "Exporter la liste au format" },
    { href: `${base}/liste.csv`, libelle: "CSV", prefixe: "Exporter la liste au format" },
    { href: `${base}/liste.pdf`, libelle: "PDF", prefixe: "Exporter la liste au format" },
  ];
}

/** Sélection du mois : note de réunion PDF, Excel, CSV. */
export function formatsSelection(moisReunion: string): FormatExport[] {
  const base = `/api/v1/exports/${moisReunion}`;
  return [
    { href: `${base}/note.pdf`, libelle: "Note PDF", prefixe: "Exporter la sélection en" },
    { href: `${base}/selection.xlsx`, libelle: "Excel", prefixe: "Exporter la sélection au format" },
    { href: `${base}/selection.csv`, libelle: "CSV", prefixe: "Exporter la sélection au format" },
  ];
}

/**
 * Formats d'export côte à côte sous l'intitulé « Exporter ». Les liens restent de vrais liens de téléchargement
 * (Tab, Entrée) ; en plus, comme dans une barre d'outils, les flèches, Début et Fin déplacent le focus d'un format
 * à l'autre, et Espace déclenche le lien comme un bouton. Il n'y a ni menu déroulant ni fenêtre : Échap n'a rien à
 * fermer. Le nom accessible complet (« Exporter la liste au format CSV », `aria-label`) se termine par le libellé
 * visible, qu'il contient donc (WCAG 2.5.3 : la commande vocale « CSV » trouve le lien).
 */
export function GroupeExports({
  objet,
  formats,
  description,
}: {
  objet: "liste" | "selection";
  formats: FormatExport[];
  description?: string;
}) {
  const id = useId();
  const idDescription = `${id}-description`;

  function clavier(e: KeyboardEvent<HTMLDivElement>) {
    const liens = Array.from(e.currentTarget.querySelectorAll<HTMLAnchorElement>("a[href]"));
    const i = liens.indexOf(document.activeElement as HTMLAnchorElement);
    if (i < 0) return;
    let cible: number | null = null;
    if (e.key === "ArrowRight" || e.key === "ArrowDown") cible = (i + 1) % liens.length;
    else if (e.key === "ArrowLeft" || e.key === "ArrowUp") cible = (i - 1 + liens.length) % liens.length;
    else if (e.key === "Home") cible = 0;
    else if (e.key === "End") cible = liens.length - 1;
    else if (e.key === " ") {
      e.preventDefault(); // pas de défilement de la page
      liens[i].click();
      return;
    }
    if (cible !== null) {
      e.preventDefault();
      liens[cible].focus();
    }
  }

  return (
    <div
      role="group"
      aria-labelledby={id}
      aria-describedby={description ? idDescription : undefined}
      data-objet={objet}
      onKeyDown={clavier}
      className="flex flex-wrap items-center gap-2"
    >
      {description ? (
        <span id={idDescription} className="basis-full text-sm text-texte-doux sm:basis-auto sm:pr-2">
          {description}
        </span>
      ) : null}
      <span id={id} className="inline-flex items-center gap-2 pr-1 text-sm font-bold">
        <Download aria-hidden="true" className="size-4" />
        Exporter
      </span>
      {formats.map((f) => (
        <a key={f.href} href={f.href} download aria-label={`${f.prefixe} ${f.libelle}`} className={LIEN_EXPORT}>
          {f.libelle}
        </a>
      ))}
    </div>
  );
}
