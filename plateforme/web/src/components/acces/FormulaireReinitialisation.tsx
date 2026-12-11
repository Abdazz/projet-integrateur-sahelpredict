"use client";

import { useEffect, useState, type FormEvent } from "react";
import { ChampMotDePasse } from "@/components/formulaires/ChampTexte";
import { MessageConfirmation, MessageErreur } from "@/components/formulaires/MessageErreur";
import { apiClient } from "@/lib/api/client";
import { MESSAGE_RESEAU, messageDErreur } from "@/lib/api/erreurs";
import { LONGUEUR_MIN_MOT_DE_PASSE, erreurMotDePasseNouveau } from "@/lib/validation";
import { BoutonEnvoi, LienTexte } from "./elements";

const LIEN_INVALIDE = "Lien invalide ou expiré.";

/**
 * Le jeton arrive dans l'adresse (`?jeton=...`). Il est lu une fois, gardé en mémoire seulement,
 * puis retiré de l'adresse visible (historique, capture d'écran). Il n'est jamais écrit dans la console.
 * `undefined` : pas encore lu (premier rendu, identique côté serveur) ; `null` : aucun jeton.
 */
export function FormulaireReinitialisation() {
  const [jeton, setJeton] = useState<string | null | undefined>(undefined);
  const [erreurs, setErreurs] = useState<{ nouveau?: string; confirmation?: string }>({});
  const [messageApi, setMessageApi] = useState<string>();
  const [lienMort, setLienMort] = useState(false);
  const [termine, setTermine] = useState(false);
  const [enCours, setEnCours] = useState(false);

  // Lecture unique d'un système externe (l'adresse du navigateur) au montage : seul moyen d'éviter
  // un écart entre le rendu serveur et le rendu client.
  /* eslint-disable react-hooks/set-state-in-effect */
  useEffect(() => {
    const lu = new URLSearchParams(window.location.search).get("jeton");
    if (lu) {
      setJeton(lu);
      window.history.replaceState(null, "", window.location.pathname);
    } else {
      // Second passage du mode strict : l'adresse est déjà nettoyée, on garde le jeton lu.
      setJeton((courant) => courant ?? null);
    }
  }, []);
  /* eslint-enable react-hooks/set-state-in-effect */

  async function soumettre(evenement: FormEvent<HTMLFormElement>) {
    evenement.preventDefault();
    const formulaire = evenement.currentTarget;
    const d = new FormData(formulaire);
    const nouveau = String(d.get("nouveau") ?? "");
    const confirmation = String(d.get("confirmation") ?? "");
    const prochaines = {
      nouveau: erreurMotDePasseNouveau(nouveau),
      confirmation:
        confirmation === ""
          ? "Saisissez de nouveau le mot de passe pour le confirmer."
          : confirmation !== nouveau
            ? "Les deux mots de passe ne sont pas identiques."
            : undefined,
    };
    setErreurs(prochaines);
    setMessageApi(undefined);
    if (prochaines.nouveau || prochaines.confirmation) {
      const premier = prochaines.nouveau ? "nouveau" : "confirmation";
      (formulaire.elements.namedItem(premier) as HTMLElement | null)?.focus();
      return;
    }
    if (!jeton) {
      setLienMort(true);
      return;
    }

    setEnCours(true);
    try {
      const { response, error } = await apiClient.POST("/api/v1/auth/reinitialiser", {
        body: { jeton, mot_de_passe: nouveau },
      });
      if (response.ok) {
        setTermine(true);
        setEnCours(false);
        return;
      }
      const message = messageDErreur(error);
      if (response.status === 400 || message === LIEN_INVALIDE) setLienMort(true);
      setMessageApi(message);
    } catch {
      setMessageApi(MESSAGE_RESEAU);
    }
    setEnCours(false);
  }

  if (termine) {
    return (
      <div className="space-y-6">
        <MessageConfirmation titre="Mot de passe enregistré">
          <p>Vous pouvez maintenant vous connecter avec votre nouveau mot de passe.</p>
        </MessageConfirmation>
        <p className="text-sm">
          <LienTexte href="/connexion">Aller à la connexion</LienTexte>
        </p>
      </div>
    );
  }

  if (jeton === null || lienMort) {
    return (
      <div className="space-y-6">
        <MessageErreur>{messageApi ?? LIEN_INVALIDE}</MessageErreur>
        <p className="text-base leading-7 text-texte-doux">
          Le lien a peut-être déjà servi ou dépassé sa durée de validité de 72&nbsp;heures. Demandez-en un nouveau.
        </p>
        <p className="text-sm">
          <LienTexte href="/mot-de-passe-oublie">Mot de passe oublié&nbsp;?</LienTexte>
        </p>
      </div>
    );
  }

  return (
    <form onSubmit={soumettre} noValidate className="space-y-5">
      <MessageErreur>{messageApi}</MessageErreur>
      <ChampMotDePasse
        label="Nouveau mot de passe"
        name="nouveau"
        autoComplete="new-password"
        required
        aide={`${LONGUEUR_MIN_MOT_DE_PASSE} caractères au minimum. Une phrase de passe facile à retenir convient très bien.`}
        erreur={erreurs.nouveau}
      />
      <ChampMotDePasse
        label="Confirmer le mot de passe"
        name="confirmation"
        autoComplete="new-password"
        required
        erreur={erreurs.confirmation}
      />
      <BoutonEnvoi enCours={enCours} libelle="Enregistrer le mot de passe" libelleEnCours="Enregistrement…" />
    </form>
  );
}
