import type { Metadata } from "next";
import { EnteteAcces } from "@/components/acces/elements";
import { FormulaireOubli } from "@/components/acces/FormulaireOubli";
import { lireConfiguration } from "@/lib/configuration-serveur";

export const metadata: Metadata = { title: "Mot de passe oublié" };

const MESSAGE_SANS_COURRIELS =
  "Les courriels ne sont pas encore en service : contactez l'équipe SahelPredict pour obtenir un nouveau lien.";

export default async function PageMotDePasseOublie() {
  const configuration = await lireConfiguration();
  if (!configuration.courriels_actifs) {
    return (
      <>
        <EnteteAcces titre="Mot de passe oublié" />
        <p role="status" className="text-base leading-7">
          {configuration.message_courriels_desactives ?? MESSAGE_SANS_COURRIELS}
        </p>
      </>
    );
  }
  return (
    <>
      <EnteteAcces titre="Mot de passe oublié">
        Saisissez l&apos;adresse de votre compte. Si elle correspond à un compte actif, vous
        recevrez un lien pour choisir un nouveau mot de passe.
      </EnteteAcces>
      <FormulaireOubli />
    </>
  );
}
