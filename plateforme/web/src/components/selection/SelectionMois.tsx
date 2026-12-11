"use client";

import { Download } from "lucide-react";
import Link from "next/link";
import { useRef, useState } from "react";
import { apiClient } from "@/lib/api/client";
import { MESSAGE_RESEAU } from "@/lib/api/erreurs";
import { messageApi } from "@/lib/api/messages";
import type { components } from "@/lib/api/types";
import { avecReunion } from "@/lib/reunion";
import { cleLigne as cle } from "@/lib/use-selection";
import { LigneSelection } from "./LigneSelection";

type Ligne = components["schemas"]["LignePrevision"];
type Element = components["schemas"]["SelectionSortie"];
type CodeCereale = "mil" | "sorgho" | "mais";

const LIEN_EXPORT =
  "inline-flex h-11 items-center gap-2 rounded-lg border border-bordure-forte bg-fond px-4 text-sm font-bold text-texte hover:bg-surface focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-marque";

/**
 * Sélection d'un mois de réunion : lignes avec note, retrait (annulable, retour en arrière si l'API
 * refuse) et exports. Elle n'utilise pas `useSelection` : ce hook sert à basculer une case (ajout ou retrait
 * optimiste d'une ligne de la liste) ; ici la page gère une liste d'éléments avec leur note, un retrait annulable
 * et l'enregistrement de la note. Seule la clé de ligne est partagée. `lignes` sont les prévisions du mois, jointes par marché et céréale.
 */
export function SelectionMois({
  moisReunion,
  libelleMois,
  elements,
  lignes,
  reference,
  reunion,
}: {
  moisReunion: string;
  libelleMois: string;
  elements: Element[];
  lignes: Ligne[];
  reference: boolean;
  /** Valeur de `?reunion=` portée par la page (null : réunion par défaut). */
  reunion: string | null;
}) {
  const [liste, setListe] = useState(elements);
  const [retraits, setRetraits] = useState<Record<string, boolean>>({});
  const [annonce, setAnnonce] = useState<{ texte: string; annulable: Element | null } | null>(null);
  const [erreur, setErreur] = useState<string | null>(null);
  const enCours = useRef(new Set<string>());
  const prevision = new Map(lignes.map((l) => [cle(l), l]));
  const chemin = (e: Element) => ({
    params: { path: { mois_reunion: moisReunion, market_id: e.market_id, cereale: e.cereale as CodeCereale } },
  });

  async function enregistrer(e: Element, note: string) {
    let reponse;
    try {
      reponse = await apiClient.PUT("/api/v1/selections/{mois_reunion}/{market_id}/{cereale}", {
        ...chemin(e),
        body: { note },
      });
    } catch {
      throw new Error(`La note n'a pas pu être enregistrée. ${MESSAGE_RESEAU}`);
    }
    if (!reponse.response.ok) {
      throw new Error(messageApi(reponse.error));
    }
    setListe((l) => l.map((x) => (cle(x) === cle(e) ? { ...x, note } : x)));
  }

  async function retirer(e: Element) {
    const k = cle(e);
    if (enCours.current.has(k)) return;
    enCours.current.add(k);
    setRetraits((r) => ({ ...r, [k]: true }));
    setErreur(null);
    setAnnonce(null);
    let echec = false;
    try {
      const { response } = await apiClient.DELETE("/api/v1/selections/{mois_reunion}/{market_id}/{cereale}", chemin(e));
      echec = !response.ok;
    } catch {
      echec = true;
    }
    if (echec) {
      setErreur(`${e.marche} (${e.cereale}) n'a pas pu être retiré de la sélection. Vérifiez votre connexion, puis réessayez.`);
    } else {
      setListe((l) => l.filter((x) => cle(x) !== k));
      setAnnonce({ texte: `${e.marche} a été retiré de votre sélection.`, annulable: e });
    }
    enCours.current.delete(k);
    setRetraits((r) => ({ ...r, [k]: false }));
  }

  async function annuler(e: Element) {
    setErreur(null);
    let reponse;
    try {
      reponse = await apiClient.PUT("/api/v1/selections/{mois_reunion}/{market_id}/{cereale}", {
        ...chemin(e),
        body: { note: e.note },
      });
    } catch {
      reponse = null;
    }
    if (!reponse?.response.ok) {
      setErreur(`${e.marche} n'a pas pu être remis dans la sélection. Ajoutez-le de nouveau depuis la liste des prévisions.`);
      setAnnonce(null);
      return;
    }
    setListe((l) =>
      [...l, e].sort((a, b) => a.region.localeCompare(b.region) || a.marche.localeCompare(b.marche) || a.cereale.localeCompare(b.cereale)),
    );
    setAnnonce({ texte: `${e.marche} est de nouveau dans votre sélection.`, annulable: null });
  }

  const vide = liste.length === 0;
  const n = liste.length;

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-x-6 gap-y-3">
        <p className="text-base font-bold">
          {vide ? "Aucun marché sélectionné" : `${n} ${n > 1 ? "lignes sélectionnées" : "ligne sélectionnée"}`} pour {libelleMois}
        </p>
        <div className="flex flex-wrap gap-3">
          <a href={`/api/v1/exports/${moisReunion}/note.pdf`} download className={LIEN_EXPORT}>
            <Download aria-hidden="true" className="size-4" />
            Télécharger la note (PDF)
          </a>
          <a href={`/api/v1/exports/${moisReunion}/selection.xlsx`} download className={LIEN_EXPORT}>
            <Download aria-hidden="true" className="size-4" />
            Exporter (Excel)
          </a>
        </div>
      </div>

      <div role="status" aria-live="polite" className="text-sm">
        {annonce ? (
          <p className="flex flex-wrap items-center gap-x-3 gap-y-1">
            <span>{annonce.texte}</span>
            {annonce.annulable ? (
              <button
                type="button"
                onClick={() => void annuler(annonce.annulable!)}
                className="font-bold text-marque underline underline-offset-4 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-marque"
              >
                Annuler
              </button>
            ) : null}
          </p>
        ) : null}
      </div>

      {erreur ? (
        <p role="alert" className="rounded-lg border border-bordure border-l-[6px] border-l-donnee-alerte bg-surface px-4 py-3 text-sm">
          {erreur}
        </p>
      ) : null}

      {vide ? (
        <div className="max-w-2xl space-y-2 rounded-lg border border-bordure bg-surface p-6 text-base leading-7">
          <p>
            Votre sélection de {libelleMois} est vide. Cochez des marchés dans la liste des prévisions ou sur la fiche
            d&apos;un marché pour préparer la réunion.
          </p>
          <p>
            <Link href={avecReunion("/marches", reunion)} className="font-bold text-marque underline underline-offset-4">
              Aller à la liste des prévisions
            </Link>
          </p>
          <p className="text-sm text-texte-doux">
            La note PDF reste téléchargeable : elle présente alors la réunion sans marché retenu.
          </p>
        </div>
      ) : (
        <ul className="grid gap-4 lg:grid-cols-2">
          {liste.map((e) => (
            <LigneSelection
              key={cle(e)}
              marche={e.marche}
              regionLibelle={prevision.get(cle(e))?.region_libelle ?? e.region}
              cereale={prevision.get(cle(e))?.cereale_libelle ?? e.cereale}
              ligne={prevision.get(cle(e)) ?? null}
              noteInitiale={e.note}
              enregistrer={(note) => enregistrer(e, note)}
              onRetirer={() => void retirer(e)}
              retraitEnCours={retraits[cle(e)] ?? false}
              hrefMarche={avecReunion(`/marches/${e.market_id}`, reunion)}
              modeReference={reference}
            />
          ))}
        </ul>
      )}
    </div>
  );
}
