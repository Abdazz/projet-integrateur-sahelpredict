import type { Metadata } from "next";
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
  return <FormulaireDesabonnement jeton={typeof jeton === "string" && jeton !== "" ? jeton : null} />;
}
