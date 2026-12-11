"use client";

import { useRef, useState, type FormEvent } from "react";
import { ChampMotDePasse, ChampTexte } from "@/components/formulaires/ChampTexte";
import { AnnonceErreurs, useFocusPremiereErreur } from "@/components/formulaires/erreursFormulaire";
import { MessageErreur } from "@/components/formulaires/MessageErreur";
import { suiteSure } from "@/lib/acces";
import { apiClient } from "@/lib/api/client";
import { MESSAGE_RESEAU, messageDErreur } from "@/lib/api/erreurs";
import { erreurCourriel, erreurObligatoire } from "@/lib/validation";
import { BoutonEnvoi, LienTexte } from "./elements";

export function FormulaireConnexion({ suite }: { suite: string }) {
  const formulaire = useRef<HTMLFormElement>(null);
  const [erreurs, setErreurs] = useState<{ courriel?: string; mot_de_passe?: string }>({});
  const [messageApi, setMessageApi] = useState<string>();
  const [enCours, setEnCours] = useState(false);
  const [tentative, setTentative] = useState(0);
  useFocusPremiereErreur(formulaire, tentative);

  async function soumettre(evenement: FormEvent<HTMLFormElement>) {
    evenement.preventDefault();
    const donnees = new FormData(evenement.currentTarget);
    const courriel = String(donnees.get("courriel") ?? "").trim();
    const motDePasse = String(donnees.get("mot_de_passe") ?? "");
    const prochaines = {
      courriel: erreurCourriel(courriel),
      mot_de_passe: erreurObligatoire(motDePasse) && "Renseignez votre mot de passe.",
    };
    setErreurs(prochaines);
    setMessageApi(undefined);
    if (prochaines.courriel || prochaines.mot_de_passe) {
      setTentative((t) => t + 1);
      return;
    }

    setEnCours(true);
    try {
      const { response, error } = await apiClient.POST("/api/v1/auth/connexion", {
        body: { courriel, mot_de_passe: motDePasse },
      });
      if (response.ok) {
        // Navigation complète : le layout serveur relit le cookie de session et le proxy le voit.
        window.location.assign(suiteSure(suite));
        return;
      }
      setMessageApi(messageDErreur(error));
    } catch {
      setMessageApi(MESSAGE_RESEAU);
    }
    setEnCours(false);
  }

  return (
    <form ref={formulaire} onSubmit={soumettre} noValidate className="space-y-5">
      <AnnonceErreurs nombre={Object.values(erreurs).filter(Boolean).length} />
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
        erreur={erreurs.courriel}
      />
      <ChampMotDePasse
        label="Mot de passe"
        name="mot_de_passe"
        autoComplete="current-password"
        required
        erreur={erreurs.mot_de_passe}
      />
      <div className="flex justify-end">
        <LienTexte href="/mot-de-passe-oublie" className="text-sm">
          Mot de passe oublié&nbsp;?
        </LienTexte>
      </div>
      <BoutonEnvoi enCours={enCours} libelle="Se connecter" libelleEnCours="Connexion en cours…" />
    </form>
  );
}
