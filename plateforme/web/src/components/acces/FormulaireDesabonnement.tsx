"use client";

import { useEffect, useRef, useState } from "react";
import { MessageConfirmation, MessageErreur } from "@/components/formulaires/MessageErreur";
import { apiClient } from "@/lib/api/client";
import { MESSAGE_RESEAU, messageDErreur } from "@/lib/api/erreurs";
import { BoutonEnvoi, EnteteAcces, LienTexte } from "./elements";

const TITRE = "Ne plus recevoir les courriels de publication";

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
  const confirmation = useRef<HTMLDivElement>(null);

  // Le bouton disparaît au succès : le focus passe à la confirmation (sinon il tomberait sur le corps de la page).
  useEffect(() => {
    if (succes) confirmation.current?.focus();
  }, [succes]);

  if (!jeton) {
    return (
      <div className="space-y-6">
        <EnteteAcces titre={TITRE} />
        <MessageErreur>{MESSAGE_LIEN_INCOMPLET}</MessageErreur>
        <p className="text-sm">
          <LienTexte href="/connexion">Retour à la connexion</LienTexte>
        </p>
      </div>
    );
  }

  async function confirmer() {
    if (enCours) return;
    setEnCours(true);
    setErreur(undefined);
    try {
      const { response, data, error } = await apiClient.POST("/api/v1/notifications/desabonnement", {
        body: { jeton: jeton as string },
      });
      if (response.ok) {
        setSucces(data?.message ?? "Vous ne recevrez plus de courriel à chaque publication.");
        // Le jeton n'a plus d'utilité dans l'adresse (historique, capture d'écran).
        window.history.replaceState(null, "", window.location.pathname);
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
      <div ref={confirmation} tabIndex={-1} className="space-y-6 outline-none">
        <EnteteAcces titre={TITRE} />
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
      <EnteteAcces titre={TITRE}>
        Vous recevez un courriel à chaque publication des prévisions parce que vous avez activé cette option dans votre
        compte. Rien ne change tant que vous n&apos;avez pas cliqué sur le bouton ci-dessous.
      </EnteteAcces>
      <MessageErreur>{erreur}</MessageErreur>
      <BoutonEnvoi enCours={enCours} libelle="Ne plus recevoir ces courriels" libelleEnCours="Enregistrement…" />
    </form>
  );
}
