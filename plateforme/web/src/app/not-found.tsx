import { ContenuIntrouvable } from "@/components/coquille/ContenuIntrouvable";

export const metadata = { title: "Page introuvable" };

/**
 * Page 404 de la racine, rendue dans la seule mise en page racine (adresse qu'aucune route ne couvre) :
 * elle porte donc sa propre zone principale. Dans l'application, `(app)/not-found.tsx` prend le relais,
 * sans `<main>` (celui de la coquille).
 */
export default function PageIntrouvable() {
  return (
    <main id="contenu" className="mx-auto w-full max-w-7xl flex-1 px-4 py-8 sm:px-6">
      <ContenuIntrouvable />
    </main>
  );
}
