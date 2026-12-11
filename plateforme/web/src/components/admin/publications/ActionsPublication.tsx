"use client";

import { useRouter } from "next/navigation";
import { useId, useRef, useState } from "react";
import { DialogueConfirmation } from "@/components/admin/comptes/DialogueConfirmation";
import { peutPublier, type PublicationDetail } from "@/lib/admin/etapes";
import { apiClient } from "@/lib/api/client";
import { MESSAGE_RESEAU } from "@/lib/api/erreurs";
import { messageReponse } from "@/lib/api/messages";
import { formatMois } from "@/lib/format";

const NBSP = " ";

/** Texte de la confirmation de « Publier » (fixé par le cahier des charges). */
export const TEXTE_PUBLIER = `Publier rend ces prévisions visibles par tous les utilisateurs et charge les nouveaux prix${NBSP}; une publication ne peut plus être modifiée.`;

const BOUTON =
  "inline-flex min-h-11 items-center justify-center rounded-lg px-5 text-base font-bold focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-marque disabled:cursor-not-allowed disabled:opacity-60";
const BOUTON_PRINCIPAL = `${BOUTON} bg-marque text-primary-foreground hover:opacity-90`;
const BOUTON_SECONDAIRE = `${BOUTON} border border-bordure-forte bg-fond text-texte hover:bg-surface`;

type Action = "publier" | "abandonner";

/**
 * Décision sur un brouillon : case de prise de connaissance (si des contrôles sont à examiner), « Publier » et
 * « Abandonner », chacun avec confirmation. Rien n'est proposé si la publication n'est pas un brouillon. Les refus
 * de l'API (409, 422) s'affichent tels quels dans la confirmation, et la page est rafraîchie à sa fermeture (état
 * éventuellement changé par une autre personne) ; après un succès, la page est rafraîchie et le
 * focus va au message de résultat (`role="status"`), qui reste affiché quand les boutons disparaissent.
 */
export function ActionsPublication({ detail }: { detail: PublicationDetail }) {
  const routeur = useRouter();
  const { publication } = detail;
  const titreId = useId();
  const raisonId = useId();
  const [acquitte, setAcquitte] = useState(false);
  const [message, setMessage] = useState<string | null>(null);
  // Le dialogue garde son action pendant la transition de sortie : seul `ouvert` change à la fermeture.
  const [action, setAction] = useState<Action>("publier");
  const [ouvert, setOuvert] = useState(false);
  const zoneMessage = useRef<HTMLDivElement>(null);
  const focusApresDialogue = useRef(false);
  // Refus de l'API (une autre personne a pu publier ou abandonner entre-temps) : la page est rafraîchie à la
  // fermeture de la boîte, jamais pendant que son message est affiché.
  const rafraichirALaFermeture = useRef(false);

  const brouillon = publication.statut === "brouillon";
  if (!brouillon && message === null) return null;

  const { possible, raison } = peutPublier(detail, acquitte);
  const origine = formatMois(publication.mois_origine);

  function ouvrir(a: Action) {
    setAction(a);
    setOuvert(true);
  }

  function focusFinal(): HTMLElement | boolean | null {
    if (!focusApresDialogue.current) return true;
    focusApresDialogue.current = false;
    return zoneMessage.current;
  }

  async function executer(): Promise<string | undefined> {
    const params = { params: { path: { publication_id: publication.id } } };
    try {
      const r =
        action === "publier"
          ? await apiClient.POST("/api/v1/admin/publications/{publication_id}/publier", { ...params, body: { acquittement: acquitte } })
          : await apiClient.POST("/api/v1/admin/publications/{publication_id}/abandonner", params);
      if (!r.response.ok) {
        rafraichirALaFermeture.current = true;
        return messageReponse(r.response.status, r.error);
      }
    } catch {
      return MESSAGE_RESEAU;
    }
    setMessage(
      action === "publier"
        ? `Publication n°${NBSP}${publication.id} publiée${NBSP}: ses prévisions sont maintenant visibles par tous les utilisateurs.`
        : `Publication n°${NBSP}${publication.id} abandonnée${NBSP}: ses prévisions ne seront jamais visibles des analystes. Vous pouvez préparer une nouvelle publication.`,
    );
    focusApresDialogue.current = true;
    rafraichirALaFermeture.current = false; // déjà rafraîchie ici
    routeur.refresh();
    return undefined;
  }

  const confirmation =
    action === "publier"
      ? { titre: `Publier les prévisions d'origine ${origine}${NBSP}?`, description: TEXTE_PUBLIER, libelle: "Confirmer la publication" }
      : {
          titre: `Abandonner ce brouillon${NBSP}?`,
          description: `Les prévisions d'origine ${origine} ne seront jamais visibles des analystes et aucun prix ne sera chargé. Le brouillon reste consultable dans la liste des publications.`,
          libelle: "Confirmer l'abandon",
        };

  return (
    <section id="decision" aria-labelledby={titreId} className="space-y-4 rounded-lg border border-bordure p-5">
      <h2 id={titreId} className="text-xl font-bold">
        Décision
      </h2>
      <div ref={zoneMessage} tabIndex={-1} role="status" className="rounded-lg outline-offset-2 focus-visible:outline-2 focus-visible:outline-marque">
        {message ? <p className="rounded-lg border border-bordure border-l-[6px] border-l-donnee-stable bg-surface px-4 py-3 text-base">{message}</p> : null}
      </div>

      {brouillon ? (
        <>
          {detail.acquittement_requis ? (
            <label className="flex min-h-11 cursor-pointer items-start gap-3 text-base leading-7">
              <input
                type="checkbox"
                checked={acquitte}
                onChange={(e) => setAcquitte(e.target.checked)}
                className="mt-1.5 size-5 shrink-0 cursor-pointer accent-marque"
              />
              <span>J&apos;ai pris connaissance des contrôles à examiner</span>
            </label>
          ) : null}
          {raison ? (
            <p id={raisonId} className="max-w-2xl text-base leading-7">
              {raison}
            </p>
          ) : null}
          <div className="flex flex-wrap gap-3">
            <button
              type="button"
              disabled={!possible}
              aria-describedby={raison ? raisonId : undefined}
              onClick={() => ouvrir("publier")}
              className={BOUTON_PRINCIPAL}
            >
              Publier
            </button>
            <button type="button" onClick={() => ouvrir("abandonner")} className={BOUTON_SECONDAIRE}>
              Abandonner
            </button>
          </div>
        </>
      ) : null}

      <DialogueConfirmation
        open={ouvert}
        titre={confirmation.titre}
        description={confirmation.description}
        libelleConfirmer={confirmation.libelle}
        onOpenChange={(o) => {
          if (o) return;
          setOuvert(false);
          if (rafraichirALaFermeture.current) {
            rafraichirALaFermeture.current = false;
            routeur.refresh();
          }
        }}
        finalFocus={focusFinal}
        onConfirmer={executer}
      />
    </section>
  );
}
