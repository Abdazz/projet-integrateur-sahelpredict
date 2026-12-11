import Link from "next/link";
import type { ReactNode } from "react";
import { CoquilleApplication } from "@/components/coquille/CoquilleApplication";
import { PiedDePage } from "@/components/coquille/PiedDePage";
import { Logo } from "@/components/Logo";
import { BoutonTheme } from "@/components/theme/BoutonTheme";
import { apiServeur } from "@/lib/api/serveur";

/**
 * Pages légales : lisibles avec ou sans session (le formulaire de demande d'accès collecte des données
 * personnelles). Avec une session valide, elles s'affichent dans la coquille de l'application ; sinon,
 * dans une coquille minimale (logo, thème, retour à la connexion).
 */
export default async function MiseEnPageLegale({ children }: { children: ReactNode }) {
  const api = await apiServeur({ redirigerSi401: false });
  const moi = await api.GET("/api/v1/moi").catch(() => null);
  if (moi?.response.ok) return <CoquilleApplication>{children}</CoquilleApplication>;

  return (
    <div className="flex min-h-dvh flex-col">
      <header className="border-b border-bordure bg-fond">
        <div className="mx-auto flex w-full max-w-7xl items-center justify-between gap-4 px-4 py-3 sm:px-6">
          <Link href="/connexion" className="block rounded-md" aria-label="SahelPredict : page de connexion">
            <Logo hauteur={34} priorite={false} />
          </Link>
          <div className="flex items-center gap-4">
            <Link href="/connexion" className="text-sm font-bold text-marque underline underline-offset-4">
              Se connecter
            </Link>
            <BoutonTheme />
          </div>
        </div>
      </header>
      <main id="contenu" tabIndex={-1} className="mx-auto w-full max-w-7xl flex-1 px-4 py-8 outline-none sm:px-6">
        {children}
      </main>
      <PiedDePage avecMethode={false} />
    </div>
  );
}
