"use client";

import { useState } from "react";
import { MessageConfirmation, MessageErreur } from "@/components/formulaires/MessageErreur";
import { apiClient } from "@/lib/api/client";
import { MESSAGE_RESEAU, messageDErreur } from "@/lib/api/erreurs";
import { BoutonEnvoi, LienTexte } from "./elements";

export const MESSAGE_LIEN_INCOMPLET = "Lien incomplet : ouvrez le lien reçu par courriel.";

/**
 * Désabonnement par le lien du courriel. Aucune requête au chargement (un antivirus ou un aperçu de messagerie
 * ouvre le lien en GET) : seul le clic sur le bouton envoie le jeton, en POST. Le message de l'API est affiché tel
 * quel : `role="status"` en cas de succès, `role="alert"` sinon.
 */
export function FormulaireDesabonnement({ jeton }: { jeton: string | null }) {
  const [enCours, setEnCours] = useState(false);
  const [succes, setSucces] = useState<string>();
  const [erreur, setErreur] = useState<string>();

  if (!jeton) {
    return (
      <div className="space-y-6">
        <MessageErreur>{MESSAGE_LIEN_INCOMPLET}</MessageErreur>
        <p className="text-sm">
          <LienTexte href="/connexion">Retour à la connexion</LienTexte>
        </p>
      </div>
    );
  }

  async function confirmer() {
    setEnCours(true);
    setErreur(undefined);
    try {
      const { response, data, error } = await apiClient.POST("/api/v1/notifications/desabonnement", {
        body: { jeton: jeton as string },
      });
      if (response.ok) {
        setSucces(data?.message ?? "Vous ne recevrez plus de courriel à chaque publication.");
      } else {
        setErreur(messageDErreur(error));
      }
    } catch {
      setErreur(MESSAGE_RESEAU);
    }
    setEnCours(false);
  }

  if (succes) {
    return (
      <div className="space-y-6">
        <MessageConfirmation titre="Désabonnement enregistré">
          <p>{succes}</p>
        </MessageConfirmation>
        <p className="text-sm">
          <LienTexte href="/connexion">Aller à la connexion</LienTexte>
        </p>
      </div>
    );
  }

  return (
    <form
      onSubmit={(e) => {
        e.preventDefault();
        void confirmer();
      }}
      className="space-y-5"
    >
      <MessageErreur>{erreur}</MessageErreur>
      <BoutonEnvoi enCours={enCours} libelle="Ne plus recevoir ces courriels" libelleEnCours="Enregistrement…" />
    </form>
  );
}
