import type { Metadata } from "next";
import { EnteteAcces } from "@/components/acces/elements";
import { FormulaireOubli } from "@/components/acces/FormulaireOubli";

export const metadata: Metadata = { title: "Mot de passe oublié" };

export default function PageMotDePasseOublie() {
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
