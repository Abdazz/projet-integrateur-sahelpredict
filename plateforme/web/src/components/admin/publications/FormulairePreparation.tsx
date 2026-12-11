"use client";

import { LoaderCircle } from "lucide-react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useId, useRef, useState, type FormEvent } from "react";
import type { TravailSortie } from "@/lib/admin/etapes";
import { apiClient } from "@/lib/api/client";
import { MESSAGE_RESEAU } from "@/lib/api/erreurs";
import { messageReponse } from "@/lib/api/messages";
import { SuiviEtapes } from "./SuiviEtapes";

const NBSP = " ";

/** Taille maximale du fichier déposé (même limite et même message que l'API, réponse 413). */
export const TAILLE_MAX = 50 * 1024 * 1024;
export const MESSAGE_TROP_VOLUMINEUX = "Fichier trop volumineux (50 Mo au plus).";

const BOUTON =
  "inline-flex min-h-11 items-center justify-center gap-2 rounded-lg px-5 text-base font-bold focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-marque disabled:cursor-not-allowed disabled:opacity-60";
const BOUTON_PRINCIPAL = `${BOUTON} bg-marque text-primary-foreground hover:opacity-90`;

/**
 * Formulaire de lancement d'une préparation : fichier du PAM facultatif (sans fichier, l'API télécharge les
 * données depuis HDX). La taille est contrôlée avant l'envoi ; les refus de l'API (409, 413, 422) sont affichés
 * tels quels. Envoi en multipart par le relais de même origine.
 */
export function FormulairePreparation({ onLance }: { onLance: (travail: TravailSortie) => void }) {
  const champId = useId();
  const aideId = useId();
  const erreurId = useId();
  const champ = useRef<HTMLInputElement>(null);
  const [erreur, setErreur] = useState<string | null>(null);
  const [enCours, setEnCours] = useState(false);

  async function envoyer(evenement: FormEvent<HTMLFormElement>) {
    evenement.preventDefault();
    if (enCours) return;
    setErreur(null);
    const fichier = champ.current?.files?.[0];
    if (fichier && fichier.size > TAILLE_MAX) {
      setErreur(MESSAGE_TROP_VOLUMINEUX);
      return;
    }
    const donnees = new FormData();
    if (fichier) donnees.append("fichier", fichier, fichier.name);
    setEnCours(true);
    try {
      const { data, error, response } = await apiClient.POST("/api/v1/admin/publications/preparations", {
        body: {},
        bodySerializer: () => donnees,
      });
      if (response.ok && data) {
        if (champ.current) champ.current.value = "";
        onLance(data);
      } else {
        setErreur(messageReponse(response.status, error));
      }
    } catch {
      setErreur(MESSAGE_RESEAU);
    } finally {
      setEnCours(false);
    }
  }

  return (
    <form onSubmit={(e) => void envoyer(e)} noValidate className="space-y-4">
      <div className="space-y-2">
        <label htmlFor={champId} className="block text-base font-bold">
          Fichier du PAM (facultatif){NBSP}: <span className="font-normal">sans fichier, les données sont téléchargées depuis HDX</span>
        </label>
        <p id={aideId} className="text-sm text-texte-doux">
          Fichier CSV des prix du PAM (wfp_food_prices_bfa.csv), 50{NBSP}Mo au plus.
        </p>
        <input
          ref={champ}
          id={champId}
          name="fichier"
          type="file"
          accept=".csv,text/csv"
          aria-describedby={erreur ? `${aideId} ${erreurId}` : aideId}
          aria-invalid={erreur === MESSAGE_TROP_VOLUMINEUX ? true : undefined}
          onChange={() => setErreur(null)}
          className="block w-full max-w-md rounded-lg border border-bordure-forte bg-fond text-base file:mr-3 file:min-h-11 file:cursor-pointer file:border-0 file:border-r file:border-bordure-forte file:bg-surface file:px-4 file:font-bold file:text-texte focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-marque"
        />
      </div>
      {erreur ? (
        <p id={erreurId} role="alert" className="max-w-2xl rounded-lg border border-bordure border-l-[6px] border-l-donnee-alerte bg-fond px-4 py-3 text-base">
          {erreur}
        </p>
      ) : null}
      <button type="submit" disabled={enCours} aria-busy={enCours} className={BOUTON_PRINCIPAL}>
        {enCours ? <LoaderCircle aria-hidden="true" className="size-4 motion-safe:animate-spin" /> : null}
        Lancer la préparation
      </button>
    </form>
  );
}

/**
 * Bloc « Préparer une publication » de la liste : bouton qui ouvre le formulaire (désactivé, avec la raison, si un
 * brouillon attend sa relecture ou si une préparation est en cours), puis suivi des étapes du travail lancé (ou du
 * travail en cours trouvé par la page). À la fin du travail, la page est rafraîchie (nouveau brouillon dans la liste).
 */
export function PreparationPublication({
  raisonIndisponible,
  brouillonId,
  travailEnCours,
}: {
  /** Raison pour laquelle aucune préparation ne peut être lancée (`null` : possible). */
  raisonIndisponible: string | null;
  /** Brouillon qui attend sa relecture (lien à côté de la raison). */
  brouillonId: number | null;
  /** Travail en cours (ou interrompu) au chargement de la page. */
  travailEnCours: TravailSortie | null;
}) {
  const routeur = useRouter();
  const formulaireId = useId();
  const raisonId = useId();
  const [ouvert, setOuvert] = useState(false);
  const [suivi, setSuivi] = useState<{ id: number; initial: TravailSortie } | null>(
    travailEnCours ? { id: travailEnCours.id, initial: travailEnCours } : null,
  );
  // Travail lancé ici et pas encore fini : le bouton reste désactivé même avant le rafraîchissement de la page.
  const [actif, setActif] = useState(travailEnCours !== null && travailEnCours.statut === "en_cours" && !travailEnCours.interrompu);
  const zoneSuivi = useRef<HTMLDivElement>(null);
  const [focusSuivi, setFocusSuivi] = useState(0);

  useEffect(() => {
    if (focusSuivi > 0) zoneSuivi.current?.focus();
  }, [focusSuivi]);

  const raison = raisonIndisponible ?? (actif ? `Une préparation est en cours${NBSP}: attendez sa fin.` : null);

  function lance(travail: TravailSortie) {
    setSuivi({ id: travail.id, initial: travail });
    setActif(true);
    setOuvert(false);
    setFocusSuivi((n) => n + 1);
    routeur.refresh();
  }

  function fin() {
    setActif(false);
    routeur.refresh();
  }

  return (
    <div className="space-y-4">
      <div className="space-y-2">
        <button
          type="button"
          aria-expanded={ouvert && raison === null}
          aria-controls={formulaireId}
          aria-describedby={raison ? raisonId : undefined}
          disabled={raison !== null}
          onClick={() => setOuvert((o) => !o)}
          className={BOUTON_PRINCIPAL}
        >
          Préparer une publication
        </button>
        {raison ? (
          <p id={raisonId} className="max-w-2xl text-base leading-7">
            {raison}
            {brouillonId !== null && raisonIndisponible !== null ? (
              <>
                {" "}
                <Link href={`/admin/publications/${brouillonId}`} className="font-bold text-marque underline underline-offset-4">
                  Relire le brouillon n°{NBSP}{brouillonId}
                </Link>
              </>
            ) : null}
          </p>
        ) : null}
      </div>
      <div id={formulaireId} hidden={!ouvert || raison !== null} className="max-w-3xl rounded-lg border border-bordure bg-surface p-5">
        {ouvert && raison === null ? <FormulairePreparation onLance={lance} /> : null}
      </div>
      {suivi ? (
        <div ref={zoneSuivi} tabIndex={-1} className="rounded-lg outline-offset-2 focus-visible:outline-2 focus-visible:outline-marque">
          <SuiviEtapes key={suivi.id} travailId={suivi.id} initial={suivi.initial} onFin={fin} />
        </div>
      ) : null}
    </div>
  );
}
