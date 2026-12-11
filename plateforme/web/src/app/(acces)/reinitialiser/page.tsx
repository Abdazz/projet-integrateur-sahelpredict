import type { Metadata } from "next";
import { EnteteAcces } from "@/components/acces/elements";
import { FormulaireReinitialisation } from "@/components/acces/FormulaireReinitialisation";

// Le jeton est dans l'adresse : ni référent envoyé à un tiers (en-tête défini dans next.config.ts),
// ni indexation de la page.
export const metadata: Metadata = {
  title: "Choisir votre mot de passe",
  referrer: "no-referrer",
  robots: { index: false, follow: false },
};

export default function PageReinitialiser() {
  return (
    <>
      <EnteteAcces titre="Choisir votre mot de passe">
        Après ce choix, vous pourrez vous connecter. Toute session ouverte sur ce compte sera fermée.
      </EnteteAcces>
      <FormulaireReinitialisation />
    </>
  );
}
