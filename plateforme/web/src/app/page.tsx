import { Logo } from "@/components/Logo";
import { BoutonTheme } from "@/components/theme/BoutonTheme";

export default function Accueil() {
  return (
    <main className="mx-auto flex w-full max-w-5xl flex-1 flex-col gap-6 px-6 py-8">
      <header className="flex items-center justify-between">
        <Logo />
        <BoutonTheme />
      </header>
      <h1 className="text-2xl font-bold">Tableau de bord</h1>
      <p className="text-texte-doux">
        Les écrans de l&apos;application seront ajoutés dans les tâches suivantes du lot 1.
      </p>
    </main>
  );
}
