"use client";

import { useRef, useState, type FormEvent } from "react";
import { ChampTexte } from "@/components/formulaires/ChampTexte";
import { AnnonceErreurs, useFocusPremiereErreur } from "@/components/formulaires/erreursFormulaire";
import { MessageConfirmation, MessageErreur } from "@/components/formulaires/MessageErreur";
import { apiClient } from "@/lib/api/client";
import { MESSAGE_RESEAU, messageDErreur } from "@/lib/api/erreurs";
import { erreurCourriel } from "@/lib/validation";
import { BoutonEnvoi, LienTexte } from "./elements";

export function FormulaireOubli() {
  const [erreur, setErreur] = useState<string>();
  const [messageApi, setMessageApi] = useState<string>();
  const [confirmation, setConfirmation] = useState<string>();
  const [enCours, setEnCours] = useState(false);
  const formulaire = useRef<HTMLFormElement>(null);
  const [tentative, setTentative] = useState(0);
  useFocusPremiereErreur(formulaire, tentative);

  async function soumettre(evenement: FormEvent<HTMLFormElement>) {
    evenement.preventDefault();
    const courriel = String(new FormData(evenement.currentTarget).get("courriel") ?? "").trim();
    const e = erreurCourriel(courriel);
    setErreur(e);
    setMessageApi(undefined);
    if (e) {
      setTentative((t) => t + 1);
      return;
    }
    setEnCours(true);
    try {
      const { response, data, error } = await apiClient.POST("/api/v1/auth/mot-de-passe-oublie", {
        body: { courriel },
      });
      if (response.ok) {
        setConfirmation(data?.message ?? "Si un compte correspond, un courriel vient d'être envoyé.");
        setEnCours(false);
        return;
      }
      setMessageApi(messageDErreur(error));
    } catch {
      setMessageApi(MESSAGE_RESEAU);
    }
    setEnCours(false);
  }

  if (confirmation) {
    return (
      <div className="space-y-6">
        <MessageConfirmation titre="Vérifiez votre messagerie">
          <p>{confirmation}</p>
          <p className="text-texte-doux">Le lien reçu est valable 72&nbsp;heures et ne sert qu&apos;une fois.</p>
        </MessageConfirmation>
        <p className="text-sm">
          <LienTexte href="/connexion">Retour à la connexion</LienTexte>
        </p>
      </div>
    );
  }

  return (
    <form ref={formulaire} onSubmit={soumettre} noValidate className="space-y-5">
      <AnnonceErreurs nombre={erreur ? 1 : 0} />
      <MessageErreur>{messageApi}</MessageErreur>
      <ChampTexte
        label="Adresse de courriel"
        name="courriel"
        type="email"
        autoComplete="username"
        inputMode="email"
        autoCapitalize="none"
        spellCheck={false}
        required
        maxLength={254}
        erreur={erreur}
      />
      <BoutonEnvoi enCours={enCours} libelle="Envoyer le lien" libelleEnCours="Envoi en cours…" />
      <p className="text-sm">
        <LienTexte href="/connexion">Retour à la connexion</LienTexte>
      </p>
    </form>
  );
}
