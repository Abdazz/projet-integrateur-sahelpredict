import { Suspense, type ReactNode } from "react";
import { EnTete } from "@/components/coquille/EnTete";
import { PiedDePage } from "@/components/coquille/PiedDePage";
import { chargerMoi } from "@/lib/moi-serveur";
import { optionsReunion } from "@/lib/reunion";
import { reunionParDefaut } from "@/lib/reunion-serveur";

/**
 * Coquille de l'application : lien d'évitement, en-tête (hors de <main>), contenu, pied de page.
 * Les mois proposés : le mois courant (s'il est servi par l'API) puis `GET /reunions` ; le compte et son rôle
 * (entrée « Administration »), de `GET /moi`.
 */
export async function CoquilleApplication({ children }: { children: ReactNode }) {
  // Une API injoignable ne doit pas faire tomber la coquille : le sélecteur est alors désactivé.
  const [{ publiees, courant, parDefaut }, moi] = await Promise.all([reunionParDefaut(), chargerMoi()]);
  const indisponible = publiees === null;
  const options = optionsReunion(publiees ?? [], courant);
  const nom = moi?.nom ?? "Mon compte";

  return (
    <div className="flex min-h-dvh flex-col">
      <a
        href="#contenu"
        className="sr-only focus:not-sr-only focus:fixed focus:top-2 focus:left-2 focus:z-50 focus:rounded-md focus:bg-marque focus:px-4 focus:py-2 focus:font-bold focus:text-primary-foreground"
      >
        Aller au contenu
      </a>
      <Suspense fallback={<div className="h-[61px] border-b border-bordure" />}>
        <EnTete
          options={options}
          parDefaut={parDefaut}
          nom={nom}
          indisponible={indisponible}
          estAdministrateur={moi?.role === "administrateur"}
        />
      </Suspense>
      <main id="contenu" tabIndex={-1} className="mx-auto w-full max-w-7xl flex-1 px-4 py-8 outline-none sm:px-6">
        {children}
      </main>
      <PiedDePage />
    </div>
  );
}
