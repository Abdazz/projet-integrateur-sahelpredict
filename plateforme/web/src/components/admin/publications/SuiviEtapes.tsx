"use client";

import { Circle, CircleCheck, CircleMinus, CircleX, LoaderCircle, type LucideIcon } from "lucide-react";
import Link from "next/link";
import { useEffect, useEffectEvent, useId, useState } from "react";
import { resumeEtapes, type TravailSortie } from "@/lib/admin/etapes";
import { apiClient } from "@/lib/api/client";
import { MESSAGE_RESEAU } from "@/lib/api/erreurs";
import { messageReponse } from "@/lib/api/messages";
import { formatDateHeure } from "@/lib/format";

/** Intervalle entre deux lectures du travail (ms). */
export const INTERVALLE_SONDAGE = 2000;

const NBSP = " ";

/** Icône de chaque statut d'étape (codes de l'API) ; le libellé du statut, fourni par l'API, est toujours écrit. */
const ICONES: Record<string, { icone: LucideIcon; classe: string }> = {
  a_faire: { icone: Circle, classe: "text-texte-doux" },
  en_cours: { icone: LoaderCircle, classe: "text-marque motion-safe:animate-spin" },
  ok: { icone: CircleCheck, classe: "text-texte" },
  echec: { icone: CircleX, classe: "text-donnee-alerte" },
  ignoree: { icone: CircleMinus, classe: "text-texte-doux" },
};

/**
 * Suivi des six étapes d'une préparation. Sans `fige`, le travail est lu (`GET /admin/travaux/{id}`) toutes les
 * 2 000 ms tant que son statut est `en_cours` : une seule minuterie à la fois (chaînée après chaque réponse),
 * arrêtée au démontage, sur une réponse d'erreur (message de l'API affiché) et sur un travail interrompu.
 * À la fin : lien « Relire la publication » si un brouillon a été créé, sinon le message d'échec (`role="alert"`).
 * Avec `fige` (page d'une publication), le travail fourni par la page est affiché tel quel (suivi après un
 * rafraîchissement), sans aucune lecture.
 */
export function SuiviEtapes({
  travailId,
  initial,
  fige = false,
  onFin,
}: {
  travailId: number;
  /**
   * Travail déjà lu par la page (obligatoire avec `fige`). S'il n'est plus en cours (terminé, en échec ou
   * interrompu), il est affiché sans aucune lecture ; s'il est en cours, le sondage commence par une lecture immédiate.
   */
  initial?: TravailSortie;
  fige?: boolean;
  /** Appelé une fois quand le travail n'est plus en cours (terminé, en échec ou interrompu). */
  onFin?: (travail: TravailSortie) => void;
}) {
  const [lu, setTravail] = useState<TravailSortie | null>(initial ?? null);
  // Figé : le travail affiché est celui de la page, relu à chaque rafraîchissement (Publier, Abandonner).
  const travail = fige ? (initial ?? null) : lu;
  const [erreur, setErreur] = useState<string | null>(null);
  const [reprise, setReprise] = useState(0);
  const titreId = useId();
  const finir = useEffectEvent((t: TravailSortie) => onFin?.(t));
  // Travail fourni déjà fini : rien à lire (sauf « Reprendre le suivi » après une erreur).
  const [departFinal] = useState(() => initial !== undefined && (initial.statut !== "en_cours" || initial.interrompu));

  useEffect(() => {
    if (fige || (departFinal && reprise === 0)) return;
    let actif = true;
    let minuterie: ReturnType<typeof setTimeout> | undefined;

    async function sonder() {
      let r;
      try {
        r = await apiClient.GET("/api/v1/admin/travaux/{travail_id}", { params: { path: { travail_id: travailId } } });
      } catch {
        if (actif) setErreur(MESSAGE_RESEAU);
        return;
      }
      if (!actif) return;
      if (!r.response.ok || !r.data) {
        setErreur(messageReponse(r.response.status, r.error));
        return;
      }
      setTravail(r.data);
      if (r.data.statut === "en_cours" && !r.data.interrompu) {
        minuterie = setTimeout(() => void sonder(), INTERVALLE_SONDAGE);
      } else {
        finir(r.data);
      }
    }

    void sonder();
    return () => {
      actif = false;
      clearTimeout(minuterie);
    };
  }, [travailId, fige, reprise, departFinal]);

  function reprendre() {
    setErreur(null);
    setReprise((n) => n + 1);
  }

  const resume = travail ? resumeEtapes(travail.etapes) : null;
  const enCours = travail?.statut === "en_cours" && !travail.interrompu;

  return (
    <section aria-labelledby={titreId} className="space-y-4 rounded-lg border border-bordure bg-surface p-5">
      <div className="space-y-1">
        <h2 id={titreId} className="text-xl font-bold">
          Étapes de la préparation
        </h2>
        {travail ? (
          <p className="text-sm leading-6 text-texte-doux">
            Préparation n°{NBSP}{travail.id}, lancée le {formatDateHeure(travail.debut)} par {travail.cree_par_libelle} ({travail.source_libelle}).
            Statut{NBSP}: <span className="font-bold text-texte">{travail.statut_libelle}</span>
            {resume ? ` (${resume.terminees} ${resume.terminees > 1 ? "étapes terminées" : "étape terminée"} sur ${travail.etapes.length}).` : "."}
          </p>
        ) : null}
      </div>

      <div aria-live="polite">
        {travail ? (
          <ol aria-labelledby={titreId} className="space-y-2">
            {travail.etapes.map((e) => {
              const { icone: Icone, classe } = ICONES[e.statut] ?? ICONES.a_faire;
              return (
                <li key={e.code} className="flex gap-3 rounded-md border border-bordure bg-fond px-3 py-2">
                  <Icone aria-hidden="true" className={`mt-1 size-5 shrink-0 ${classe}`} strokeWidth={2.25} />
                  <div className="min-w-0 text-base leading-7">
                    <p>
                      <span data-libelle className="font-bold">
                        {e.libelle}
                      </span>
                      <span className="text-texte-doux">
                        {NBSP}: {e.statut_libelle}
                      </span>
                    </p>
                    {e.message ? <p className="text-sm leading-6 break-words">{e.message}</p> : null}
                  </div>
                </li>
              );
            })}
          </ol>
        ) : erreur ? null : (
          <p className="text-base">Lecture de l&apos;état de la préparation…</p>
        )}
      </div>

      {erreur ? (
        <div role="alert" className="space-y-2 rounded-lg border border-bordure border-l-[6px] border-l-donnee-alerte bg-fond px-4 py-3">
          <p className="text-base">
            Suivi de la préparation interrompu{NBSP}: {erreur}
          </p>
          <button
            type="button"
            onClick={reprendre}
            className="inline-flex min-h-11 items-center rounded-lg border border-bordure-forte bg-fond px-4 text-sm font-bold hover:bg-surface focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-marque"
          >
            Reprendre le suivi
          </button>
        </div>
      ) : null}

      {travail && !enCours && resume?.echec ? (
        <div role="alert" className="space-y-1 rounded-lg border border-bordure border-l-[6px] border-l-donnee-alerte bg-fond px-4 py-3 text-base leading-7">
          <p className="font-bold">{travail.interrompu ? "Préparation interrompue" : "Échec de la préparation"}</p>
          <p>
            Étape «{NBSP}{resume.echec.libelle}{NBSP}»{NBSP}: {resume.echec.message ?? resume.echec.statut_libelle}
          </p>
          <p>
            {travail.interrompu
              ? `Le processus s'est arrêté avant la fin${NBSP}; aucun brouillon n'a été créé. Vous pouvez lancer une nouvelle préparation.`
              : "Aucun brouillon n'a été créé. Corrigez la cause si nécessaire. Vous pouvez lancer une nouvelle préparation."}
          </p>
        </div>
      ) : null}

      {travail && !fige && travail.statut === "termine" && travail.publication_id !== null ? (
        <p>
          <Link
            href={`/admin/publications/${travail.publication_id}`}
            className="inline-flex min-h-11 items-center rounded-lg bg-marque px-5 text-base font-bold text-primary-foreground hover:opacity-90 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-marque"
          >
            Relire la publication
          </Link>
        </p>
      ) : null}
    </section>
  );
}
