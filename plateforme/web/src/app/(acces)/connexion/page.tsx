import type { Metadata } from "next";
import { EnteteAcces, LienTexte } from "@/components/acces/elements";
import { FormulaireConnexion } from "@/components/acces/FormulaireConnexion";
import { suiteSure } from "@/lib/acces";

export const metadata: Metadata = { title: "Connexion" };

export default async function PageConnexion({
  searchParams,
}: {
  searchParams: Promise<{ suite?: string | string[] }>;
}) {
  const { suite } = await searchParams;
  return (
    <>
      <EnteteAcces titre="Connexion">
        Consultez les prévisions du mois et préparez la réunion de programmation.
      </EnteteAcces>
      <FormulaireConnexion suite={suiteSure(suite)} />
      <p className="border-t border-bordure pt-6 text-sm text-texte-doux">
        Pas encore de compte&nbsp;? <LienTexte href="/demande-acces">Demander un accès</LienTexte>
      </p>
    </>
  );
}
