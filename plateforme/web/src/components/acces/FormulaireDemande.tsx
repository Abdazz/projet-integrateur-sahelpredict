"use client";

import { useRef, useState, type FormEvent } from "react";
import { ChampTexte } from "@/components/formulaires/ChampTexte";
import { AnnonceErreurs, useFocusPremiereErreur } from "@/components/formulaires/erreursFormulaire";
import { MessageConfirmation, MessageErreur } from "@/components/formulaires/MessageErreur";
import { apiClient } from "@/lib/api/client";
import { MESSAGE_RESEAU, messageDErreur } from "@/lib/api/erreurs";
import { erreurCourriel, erreurObligatoire } from "@/lib/validation";
import { BoutonEnvoi, LienTexte } from "./elements";

const CHAMPS = ["nom", "organisation", "fonction", "courriel", "motif"] as const;
type Nom = (typeof CHAMPS)[number];
const MOTIF_MAX = 2000;

export function FormulaireDemande() {
  const formulaire = useRef<HTMLFormElement>(null);
  const [erreurs, setErreurs] = useState<Partial<Record<Nom, string>>>({});
  const [messageApi, setMessageApi] = useState<string>();
  const [confirmation, setConfirmation] = useState<string>();
  const [enCours, setEnCours] = useState(false);
  const [longueurMotif, setLongueurMotif] = useState(0);
  const [tentative, setTentative] = useState(0);
  useFocusPremiereErreur(formulaire, tentative);

  async function soumettre(evenement: FormEvent<HTMLFormElement>) {
    evenement.preventDefault();
    const d = new FormData(evenement.currentTarget);
    const valeur = (n: Nom) => String(d.get(n) ?? "").trim();
    const corps = {
      nom: valeur("nom"),
      organisation: valeur("organisation"),
      fonction: valeur("fonction"),
      courriel: valeur("courriel"),
      motif: valeur("motif"),
    };
    const prochaines: Partial<Record<Nom, string>> = {
      nom: erreurObligatoire(corps.nom),
      organisation: erreurObligatoire(corps.organisation),
      fonction: erreurObligatoire(corps.fonction),
      courriel: erreurCourriel(corps.courriel),
      motif: erreurObligatoire(corps.motif),
    };
    setErreurs(prochaines);
    setMessageApi(undefined);
    const enErreur = CHAMPS.filter((n) => prochaines[n]);
    if (enErreur.length > 0) {
      setTentative((t) => t + 1);
      return;
    }

    setEnCours(true);
    try {
      const { response, data, error } = await apiClient.POST("/api/v1/auth/demande-acces", {
        body: corps,
      });
      if (response.ok) {
        setConfirmation(data?.message ?? "Votre demande a été transmise.");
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
        <MessageConfirmation titre="Demande envoyée">
          <p>{confirmation}</p>
          <p className="text-texte-doux">
            L&apos;équipe SahelPredict l&apos;examine. Après validation, vous recevrez un courriel
            contenant un lien, valable 72&nbsp;heures, pour choisir votre mot de passe.
          </p>
        </MessageConfirmation>
        <p className="text-sm">
          <LienTexte href="/connexion">Retour à la connexion</LienTexte>
        </p>
      </div>
    );
  }

  return (
    <form ref={formulaire} onSubmit={soumettre} noValidate className="space-y-5">
      <AnnonceErreurs nombre={Object.values(erreurs).filter(Boolean).length} />
      <MessageErreur>{messageApi}</MessageErreur>
      <p className="text-sm text-texte-doux">Tous les champs sont obligatoires.</p>
      <ChampTexte label="Nom et prénom" name="nom" autoComplete="name" required maxLength={200} erreur={erreurs.nom} />
      <div className="grid gap-5 sm:grid-cols-2">
        <ChampTexte
          label="Organisation"
          name="organisation"
          autoComplete="organization"
          required
          maxLength={200}
          erreur={erreurs.organisation}
        />
        <ChampTexte
          label="Fonction"
          name="fonction"
          autoComplete="organization-title"
          required
          maxLength={200}
          erreur={erreurs.fonction}
        />
      </div>
      <ChampTexte
        label="Adresse de courriel professionnelle"
        name="courriel"
        type="email"
        autoComplete="email"
        inputMode="email"
        autoCapitalize="none"
        spellCheck={false}
        required
        maxLength={254}
        erreur={erreurs.courriel}
      />
      <ChampTexte
        multiligne
        label="Motif de la demande"
        name="motif"
        required
        maxLength={MOTIF_MAX}
        onChange={(e) => setLongueurMotif(e.target.value.length)}
        aide={`Dites en une ou deux phrases comment vous utiliserez les prévisions. ${longueurMotif}/${MOTIF_MAX} caractères.`}
        erreur={erreurs.motif}
      />
      <BoutonEnvoi enCours={enCours} libelle="Envoyer la demande" libelleEnCours="Envoi en cours…" />
    </form>
  );
}
