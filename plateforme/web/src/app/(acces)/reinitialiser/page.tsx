import type { Metadata } from "next";
import { FormulaireReinitialisation } from "@/components/acces/FormulaireReinitialisation";

// Le jeton est dans l'adresse : ni référent envoyé à un tiers (en-tête défini dans next.config.ts),
// ni indexation de la page. Le titre et l'introduction sont dans le composant : ils changent selon l'état du lien.
export const metadata: Metadata = {
  title: "Choisir votre mot de passe",
  referrer: "no-referrer",
  robots: { index: false, follow: false },
};

export default function PageReinitialiser() {
  return <FormulaireReinitialisation />;
}
