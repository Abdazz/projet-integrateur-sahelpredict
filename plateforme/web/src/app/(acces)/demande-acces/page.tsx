import type { Metadata } from "next";
import { EnteteAcces, LienTexte } from "@/components/acces/elements";
import { FormulaireDemande } from "@/components/acces/FormulaireDemande";
import { lireConfiguration } from "@/lib/configuration-serveur";

export const metadata: Metadata = { title: "Demande d'accès" };

const MESSAGE_FERMEE = "Les demandes d'accès sont fermées : l'accès se fait sur invitation de l'équipe SahelPredict.";

export default async function PageDemandeAcces() {
  const configuration = await lireConfiguration();
  if (!configuration.demande_acces_ouverte) {
    return (
      <>
        <EnteteAcces titre="Demander un accès" />
        <p role="status" className="text-base leading-7">
          {configuration.message_demande_fermee ?? MESSAGE_FERMEE}
        </p>
        <p className="border-t border-bordure pt-6 text-sm text-texte-doux">
          Vous avez déjà un compte&nbsp;? <LienTexte href="/connexion">Se connecter</LienTexte>
        </p>
      </>
    );
  }
  return (
    <>
      <EnteteAcces titre="Demander un accès">
        <p>L&apos;équipe SahelPredict examine chaque demande avant d&apos;ouvrir un compte.</p>
        <ol className="mt-4 list-decimal space-y-1.5 pl-5 text-sm marker:font-bold marker:text-marque">
          <li>Vous décrivez votre fonction et l&apos;usage prévu.</li>
          <li>
            Une fois la demande validée, un courriel contient un lien, valable 72&nbsp;heures.
          </li>
          <li>Ce lien vous permet de choisir votre mot de passe.</li>
        </ol>
      </EnteteAcces>
      <FormulaireDemande />
      <p className="border-t border-bordure pt-6 text-sm text-texte-doux">
        Vous avez déjà un compte&nbsp;? <LienTexte href="/connexion">Se connecter</LienTexte>
      </p>
    </>
  );
}
