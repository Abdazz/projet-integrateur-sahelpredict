import Image from "next/image";
import Link from "next/link";
import type { ReactNode } from "react";
import { IllustrationHorizon } from "@/components/acces/IllustrationHorizon";
import { Logo } from "@/components/Logo";
import { BoutonTheme } from "@/components/theme/BoutonTheme";

/**
 * Cadre des pages d'accès : à gauche (écrans larges) le panneau de marque avec le soleil-histogramme,
 * à droite le formulaire. Sur téléphone, le logo passe au-dessus du formulaire.
 */
export default function MiseEnPageAcces({ children }: { children: ReactNode }) {
  return (
    <div className="grid min-h-dvh flex-1 lg:grid-cols-[5fr_6fr]">
      <aside className="hidden flex-col justify-between bg-marque p-12 text-white dark:border-r dark:border-bordure dark:bg-surface lg:flex">
        <Image
          src="/logo/logo_horizontal_blanc.svg"
          alt="SahelPredict"
          width={193}
          height={36}
          unoptimized
          priority
        />
        <div className="space-y-10">
          <IllustrationHorizon />
          <div className="max-w-md space-y-3">
            <p className="text-2xl font-bold leading-snug">
              Sur l&apos;horizon du Sahel, les données d&apos;hier éclairent les prix de demain.
            </p>
            <p className="text-base leading-7 text-white/85">
              Prévision à trois et quatre mois des prix du mil, du sorgho et du maïs, pour
              programmer les interventions du mois suivant.
            </p>
          </div>
        </div>
        <p className="text-sm text-white/80">Espace réservé aux acteurs de la sécurité alimentaire.</p>
      </aside>

      <div className="flex min-h-dvh flex-col">
        <div className="flex items-center justify-between px-6 pt-6 sm:px-10 lg:justify-end">
          <div className="lg:hidden">
            <Logo hauteur={32} priorite={false} />
          </div>
          <BoutonTheme />
        </div>
        <main className="flex flex-1 items-center justify-center px-6 py-10 sm:px-10">
          <div className="w-full max-w-md space-y-8">{children}</div>
        </main>
        <footer className="space-y-2 px-6 pb-6 text-center text-sm text-texte-doux sm:px-10">
          <p className="lg:hidden">Espace réservé aux acteurs de la sécurité alimentaire.</p>
          <nav aria-label="Informations légales">
            <ul className="flex flex-wrap justify-center gap-x-5 gap-y-1">
              <li>
                <Link href="/mentions-legales" className="underline underline-offset-4">
                  Mentions légales
                </Link>
              </li>
              <li>
                <Link href="/confidentialite" className="underline underline-offset-4">
                  Confidentialité
                </Link>
              </li>
            </ul>
          </nav>
        </footer>
      </div>
    </div>
  );
}
