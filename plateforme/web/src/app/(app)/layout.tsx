import { Suspense, type ReactNode } from "react";
import { EnTete } from "@/components/coquille/EnTete";
import { PiedDePage } from "@/components/coquille/PiedDePage";
import { apiServeur } from "@/lib/api/serveur";
import { moisParDefaut } from "@/lib/reunion";

/**
 * Coquille de l'application : lien d'évitement, en-tête (hors de <main>), contenu, pied de page.
 * Les mois proposés viennent de `GET /reunions` ; le compte, de `GET /moi`.
 */
export default async function MiseEnPageApplication({ children }: { children: ReactNode }) {
  const api = await apiServeur();
  // Une API injoignable ne doit pas faire tomber la coquille : le sélecteur est alors désactivé.
  const [reunions, moi] = await Promise.all([
    api.GET("/api/v1/reunions").catch(() => null),
    api.GET("/api/v1/moi").catch(() => null),
  ]);
  const indisponible = !reunions?.data;
  const mois = (reunions?.data ?? []).map((r) => r.mois_reunion);
  const parDefaut = moisParDefaut(mois, new Date());
  const nom = moi?.data?.nom ?? "Mon compte";

  return (
    <div className="flex min-h-dvh flex-col">
      <a
        href="#contenu"
        className="sr-only focus:not-sr-only focus:fixed focus:top-2 focus:left-2 focus:z-50 focus:rounded-md focus:bg-marque focus:px-4 focus:py-2 focus:font-bold focus:text-primary-foreground"
      >
        Aller au contenu
      </a>
      <Suspense fallback={<div className="h-[61px] border-b border-bordure" />}>
        <EnTete mois={mois} parDefaut={parDefaut} nom={nom} indisponible={indisponible} />
      </Suspense>
      <main id="contenu" tabIndex={-1} className="mx-auto w-full max-w-7xl flex-1 px-4 py-8 outline-none sm:px-6">
        {children}
      </main>
      <PiedDePage />
    </div>
  );
}
