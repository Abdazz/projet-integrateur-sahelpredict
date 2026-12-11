"use client";

import { useRouter } from "next/navigation";
import { useEffect, useRef, useState, type ReactNode } from "react";
import { BadgeNiveau } from "@/components/admin/BadgeNiveau";
import {
  actionsPossibles,
  ACTIONS_CONFIRMEES,
  envoyerAction,
  LIBELLES_ACTIONS,
  suffixeNomAccessible,
  type Action,
  type ActionStatut,
  type CompteAdmin,
} from "@/lib/admin/comptes";
import { formatDateHeure } from "@/lib/format";
import { DialogueConfirmation } from "./DialogueConfirmation";
import { DialogueNouveauLien } from "./DialogueNouveauLien";
import { DialogueRefus } from "./DialogueRefus";

const NBSP = " ";

const NIVEAU_STATUT: Record<string, string> = { actif: "ok", en_attente: "attention", desactive: "bloquant", refuse: "bloquant" };

const BOUTON =
  "inline-flex min-h-11 items-center justify-center rounded-lg px-4 text-sm font-bold focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-marque disabled:opacity-60";
const BOUTON_PRINCIPAL = `${BOUTON} bg-marque text-primary-foreground hover:opacity-90`;
const BOUTON_SECONDAIRE = `${BOUTON} border border-bordure-forte bg-fond text-texte hover:bg-surface`;

/** Texte des boîtes de confirmation (désactiver, retirer le rôle, supprimer). */
function confirmation(action: ActionStatut, nom: string) {
  switch (action) {
    case "desactiver":
      return {
        titre: `Désactiver le compte de ${nom}${NBSP}?`,
        description: `Toutes les sessions ouvertes de ${nom} seront fermées, et la personne ne pourra plus se connecter tant que le compte n'est pas réactivé.`,
        libelle: "Confirmer la désactivation",
      };
    case "retrograder":
      return {
        titre: `Retirer le rôle d'administrateur à ${nom}${NBSP}?`,
        description: `${nom} redeviendra utilisateur${NBSP}: l'accès à l'espace d'administration lui sera retiré immédiatement.`,
        libelle: "Confirmer le retrait du rôle",
      };
    default:
      return {
        titre: `Supprimer le compte de ${nom}${NBSP}?`,
        description: `Le compte de ${nom} et ses sélections de marchés seront supprimés définitivement. Cette action est irréversible. Le journal d'audit ne conserve que l'identifiant du compte.`,
        libelle: "Confirmer la suppression",
      };
  }
}

type Dialogue = { action: Action; compte: CompteAdmin };

function Cellule({ etiquette, children }: { etiquette: string; children: ReactNode }) {
  return (
    <td className="block px-4 py-1.5 md:table-cell md:px-3 md:py-3 md:align-top">
      <span className="block text-sm font-bold text-texte-doux md:hidden">{etiquette}</span>
      {children}
    </td>
  );
}

function Dates({ c }: { c: CompteAdmin }) {
  const lignes: [string, string][] = [["Demande", c.cree_le]];
  if (c.valide_le) lignes.push(["Validé", c.valide_le]);
  if (c.refuse_le) lignes.push(["Refusé", c.refuse_le]);
  if (c.suppression_demandee_le) lignes.push(["Suppression demandée", c.suppression_demandee_le]);
  return (
    <dl className="space-y-1 text-sm">
      {lignes.map(([terme, iso]) => (
        <div key={terme}>
          <dt className="inline text-texte-doux">{terme}{NBSP}: </dt>
          <dd className="inline">{formatDateHeure(iso)}</dd>
        </div>
      ))}
    </dl>
  );
}

/**
 * Comptes de la page courante : tableau à partir de 768 px, cartes en dessous. Les actions passent par le relais
 * de même origine ; le résultat est annoncé dans une zone `role="status"` (succès) ou `role="alert"` (erreur),
 * puis la page est rafraîchie. Le serveur reste juge : ses refus (409...) sont affichés tels quels.
 */
export function TableauComptes({ comptes, moiCourriel }: { comptes: CompteAdmin[]; moiCourriel: string }) {
  const routeur = useRouter();
  const [enCours, setEnCours] = useState(false);
  const [message, setMessage] = useState<string>();
  const [erreur, setErreur] = useState<string>();
  // Le dialogue garde ses dernières valeurs pendant la transition de sortie : `ouvert` seul change à la fermeture.
  const [dialogue, setDialogue] = useState<Dialogue | null>(null);
  const [ouvert, setOuvert] = useState(false);
  const zoneMessage = useRef<HTMLDivElement>(null);
  const zoneErreur = useRef<HTMLParagraphElement>(null);
  const [demandeFocus, setDemandeFocus] = useState<{ cible: "status" | "alerte"; n: number } | null>(null);
  // Succès d'une action confirmée : le focus va au résultat à la fermeture de la boîte (finalFocus).
  const focusApresDialogue = useRef(false);
  // Le compte connecté n'est pas identifié par un numéro dans /moi : on le retrouve par son courriel.
  const moiId = comptes.find((c) => c.courriel.toLowerCase() === moiCourriel.toLowerCase())?.id ?? -1;

  useEffect(() => {
    // Le bouton cliqué peut disparaître (statut changé, compte supprimé) : le focus passe au résultat.
    if (!demandeFocus) return;
    (demandeFocus.cible === "status" ? zoneMessage.current : zoneErreur.current)?.focus();
  }, [demandeFocus]);

  function focusFinal(): HTMLElement | boolean | null {
    if (!focusApresDialogue.current) return true;
    focusApresDialogue.current = false;
    return zoneMessage.current;
  }

  async function executer(action: ActionStatut, compte: CompteAdmin, motif?: string, viaDialogue = false): Promise<string | undefined> {
    setEnCours(true);
    setMessage(undefined);
    setErreur(undefined);
    const r = await envoyerAction(action, compte, motif);
    setEnCours(false);
    if (r.ok) {
      setMessage(r.message);
      if (viaDialogue) focusApresDialogue.current = true;
      else setDemandeFocus((d) => ({ cible: "status", n: (d?.n ?? 0) + 1 }));
      routeur.refresh();
      return undefined;
    }
    return r.message;
  }

  async function declencher(action: Action, compte: CompteAdmin) {
    if (action === "lien" || action === "refuser" || ACTIONS_CONFIRMEES.includes(action)) {
      setDialogue({ action, compte });
      setOuvert(true);
      return;
    }
    const e = await executer(action, compte);
    if (e) {
      setErreur(e);
      setDemandeFocus((d) => ({ cible: "alerte", n: (d?.n ?? 0) + 1 }));
    }
  }

  const confirmee = dialogue && dialogue.action !== "lien" && dialogue.action !== "refuser" ? dialogue.action : null;
  const actif = dialogue && confirmee ? confirmation(confirmee, dialogue.compte.nom) : null;

  return (
    <div className="space-y-4">
      <div ref={zoneMessage} tabIndex={-1} role="status" className="rounded-lg outline-offset-2 focus-visible:outline-2 focus-visible:outline-marque">
        {message ? <p className="rounded-lg border border-bordure border-l-[6px] border-l-donnee-stable bg-surface px-4 py-3 text-base">{message}</p> : null}
      </div>
      {erreur ? (
        <p ref={zoneErreur} tabIndex={-1} role="alert" className="rounded-lg border border-bordure border-l-[6px] border-l-donnee-alerte bg-surface px-4 py-3 text-base">
          {erreur}
        </p>
      ) : null}

      {comptes.length === 0 ? (
        <p className="text-base leading-7">Aucun compte ne correspond à ces critères.</p>
      ) : (
        <table className="block w-full border-collapse text-left md:table">
          <caption className="sr-only">Comptes utilisateurs</caption>
          <thead className="sr-only md:not-sr-only md:table-header-group">
            <tr className="border-b border-bordure-forte text-sm">
              <th scope="col" className="px-3 py-2 font-bold">Nom et courriel</th>
              <th scope="col" className="px-3 py-2 font-bold">Organisation et fonction</th>
              <th scope="col" className="px-3 py-2 font-bold">Motif de la demande</th>
              <th scope="col" className="px-3 py-2 font-bold">Statut</th>
              <th scope="col" className="px-3 py-2 font-bold">Rôle</th>
              <th scope="col" className="px-3 py-2 font-bold">Dates</th>
              <th scope="col" className="px-3 py-2 font-bold">Actions</th>
            </tr>
          </thead>
          <tbody className="block md:table-row-group">
            {comptes.map((c) => {
              const actions = actionsPossibles(c, moiId);
              return (
                <tr
                  key={c.id}
                  className="mb-4 block rounded-lg border border-bordure bg-surface py-2 md:mb-0 md:table-row md:rounded-none md:border-0 md:border-b md:bg-transparent md:py-0"
                >
                  <th scope="row" className="block px-4 py-1.5 text-left font-normal md:table-cell md:min-w-44 md:px-3 md:py-3 md:align-top">
                    <span className="block text-sm font-bold text-texte-doux md:hidden">Nom et courriel</span>
                    <span className="block font-bold break-words">{c.nom}</span>
                    <span className="block text-sm break-all text-texte-doux">{c.courriel}</span>
                  </th>
                  <Cellule etiquette="Organisation et fonction">
                    <span className="block break-words">{c.organisation}</span>
                    <span className="block text-sm break-words text-texte-doux">{c.fonction}</span>
                  </Cellule>
                  <Cellule etiquette="Motif de la demande">
                    <p className="max-w-prose text-sm leading-6 break-words">{c.motif}</p>
                  </Cellule>
                  <Cellule etiquette="Statut">
                    <div className="flex flex-wrap gap-1.5">
                      <BadgeNiveau niveau={NIVEAU_STATUT[c.statut] ?? "attention"} libelle={c.statut_libelle} />
                      {c.suppression_demandee_le ? <BadgeNiveau niveau="attention" libelle="Suppression demandée" /> : null}
                    </div>
                    {c.motif_refus ? (
                      <p className="mt-1.5 text-sm leading-6 break-words whitespace-pre-line">
                        <span className="text-texte-doux">Motif du refus{NBSP}: </span>
                        {c.motif_refus}
                      </p>
                    ) : null}
                  </Cellule>
                  <Cellule etiquette="Rôle">{c.role_libelle}</Cellule>
                  <Cellule etiquette="Dates">
                    <Dates c={c} />
                  </Cellule>
                  <Cellule etiquette="Actions">
                    {actions.length === 0 ? (
                      <span className="text-sm text-texte-doux">Aucune action possible</span>
                    ) : (
                      <div className="flex flex-col items-stretch gap-2 md:items-start">
                        {actions.map((a) => (
                          <button
                            key={a}
                            type="button"
                            disabled={enCours}
                            onClick={() => void declencher(a, c)}
                            className={a === "valider" ? BOUTON_PRINCIPAL : BOUTON_SECONDAIRE}
                          >
                            {LIBELLES_ACTIONS[a]}
                            <span className="sr-only">{suffixeNomAccessible(a, c.nom)}</span>
                          </button>
                        ))}
                      </div>
                    )}
                  </Cellule>
                </tr>
              );
            })}
          </tbody>
        </table>
      )}

      <DialogueRefus
        open={ouvert && dialogue?.action === "refuser"}
        nom={dialogue?.compte.nom ?? ""}
        onOpenChange={(o) => {
          if (!o) setOuvert(false);
        }}
        finalFocus={focusFinal}
        onEnvoyer={(motif) => (dialogue ? executer("refuser", dialogue.compte, motif, true) : undefined)}
      />
      <DialogueNouveauLien
        open={ouvert && dialogue?.action === "lien"}
        compte={dialogue?.compte ?? null}
        onOpenChange={(o) => {
          if (!o) setOuvert(false);
        }}
      />
      <DialogueConfirmation
        open={ouvert && confirmee !== null}
        titre={actif?.titre ?? ""}
        description={actif?.description ?? ""}
        libelleConfirmer={actif?.libelle ?? ""}
        onOpenChange={(o) => {
          if (!o) setOuvert(false);
        }}
        finalFocus={focusFinal}
        onConfirmer={() => (dialogue && confirmee ? executer(confirmee, dialogue.compte, undefined, true) : undefined)}
      />
    </div>
  );
}
