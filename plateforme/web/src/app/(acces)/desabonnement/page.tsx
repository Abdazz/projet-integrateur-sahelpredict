import type { Metadata } from "next";
import { EnteteAcces } from "@/components/acces/elements";
import { FormulaireDesabonnement } from "@/components/acces/FormulaireDesabonnement";

// Le jeton est dans l'adresse : ni référent envoyé à un tiers (en-tête défini dans next.config.ts), ni indexation.
export const metadata: Metadata = {
  title: "Ne plus recevoir les courriels de publication",
  referrer: "no-referrer",
  robots: { index: false, follow: false },
};

export default async function PageDesabonnement({
  searchParams,
}: {
  searchParams: Promise<{ jeton?: string | string[] }>;
}) {
  const { jeton } = await searchParams;
  return (
    <>
      <EnteteAcces titre="Ne plus recevoir les courriels de publication">
        Vous recevez un courriel à chaque publication des prévisions parce que vous avez activé cette option dans votre
        compte. Rien ne change tant que vous n&apos;avez pas cliqué sur le bouton ci-dessous.
      </EnteteAcces>
      <FormulaireDesabonnement jeton={typeof jeton === "string" && jeton !== "" ? jeton : null} />
    </>
  );
}
