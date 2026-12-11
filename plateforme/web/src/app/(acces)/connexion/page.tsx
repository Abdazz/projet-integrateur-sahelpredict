import type { Metadata } from "next";
import { EnteteAcces, LienTexte } from "@/components/acces/elements";
import { FormulaireConnexion } from "@/components/acces/FormulaireConnexion";
import { suiteSure } from "@/lib/acces";
import { lireConfiguration } from "@/lib/configuration-serveur";

export const metadata: Metadata = { title: "Connexion" };

export default async function PageConnexion({
  searchParams,
}: {
  searchParams: Promise<{ suite?: string | string[] }>;
}) {
  const [{ suite }, configuration] = await Promise.all([searchParams, lireConfiguration()]);
  return (
    <>
      <EnteteAcces titre="Connexion">
        Consultez les prévisions du mois et préparez la réunion de programmation.
      </EnteteAcces>
      <FormulaireConnexion suite={suiteSure(suite)} />
      <p className="border-t border-bordure pt-6 text-sm text-texte-doux">
        {configuration.demande_acces_ouverte ? (
          <>
            Pas encore de compte&nbsp;? <LienTexte href="/demande-acces">Demander un accès</LienTexte>
          </>
        ) : (
          "Accès sur invitation de l'équipe SahelPredict."
        )}
      </p>
    </>
  );
}
