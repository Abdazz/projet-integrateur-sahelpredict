"use client";

import { Menu, X } from "lucide-react";
import Link from "next/link";
import { usePathname, useSearchParams } from "next/navigation";
import { useEffect, useState } from "react";
import { Logo } from "@/components/Logo";
import { BoutonTheme } from "@/components/theme/BoutonTheme";
import { avecReunion, reunionValide, type OptionReunion } from "@/lib/reunion";
import { MenuCompte, useDeconnexion } from "./MenuCompte";
import { SelecteurReunion } from "./SelecteurReunion";

const LIENS: readonly { href: string; libelle: string; sansReunion?: true }[] = [
  { href: "/", libelle: "Réunion" },
  { href: "/carte", libelle: "Carte" },
  { href: "/marches", libelle: "Marchés" },
  { href: "/regions", libelle: "Régions" },
  // Le suivi ne dépend d'aucune réunion : lien sans `?reunion=`.
  { href: "/suivi", libelle: "Suivi", sansReunion: true },
  { href: "/selection", libelle: "Ma sélection" },
  { href: "/methode", libelle: "Méthode" },
];

/** Entrée réservée aux administrateurs, après « Méthode » ; sans `?reunion=` (l'administration n'en dépend pas). */
const LIEN_ADMIN = { href: "/admin", libelle: "Administration" } as const;

function actif(chemin: string, href: string): boolean {
  return href === "/" ? chemin === "/" : chemin === href || chemin.startsWith(`${href}/`);
}

/**
 * En-tête de l'application : logo, navigation, choix de la réunion, thème, compte.
 * Sous 768 px, tout est replié dans un menu. Les liens conservent `?reunion=` quand il désigne
 * un mois qui existe. Entre 768 et 1024 px, la navigation passe sur une seconde ligne.
 * « Administration » n'apparaît que pour un administrateur (`estAdministrateur`, rôle lu par la coquille) ;
 * la garde réelle reste côté serveur (404 pour tout autre compte).
 */
export function EnTete({
  options,
  parDefaut,
  nom,
  indisponible = false,
  estAdministrateur,
}: {
  indisponible?: boolean;
  estAdministrateur: boolean;
  options: OptionReunion[];
  parDefaut: string | null;
  nom: string;
}) {
  const mois = options.map((o) => o.valeur);
  const chemin = usePathname();
  const params = useSearchParams();
  const demande = params.get("reunion");
  const [menuOuvert, setMenuOuvert] = useState(false);
  const { erreur: erreurDeconnexion, deconnecter } = useDeconnexion();
  const [cheminMenu, setCheminMenu] = useState(chemin);

  // Le menu mobile se referme quand on change de page (ajustement d'état pendant le rendu).
  if (cheminMenu !== chemin) {
    setCheminMenu(chemin);
    setMenuOuvert(false);
  }

  useEffect(() => {
    if (!menuOuvert) return;
    const surTouche = (e: KeyboardEvent) => {
      if (e.key === "Escape") setMenuOuvert(false);
    };
    document.addEventListener("keydown", surTouche);
    return () => document.removeEventListener("keydown", surTouche);
  }, [menuOuvert]);

  const reunionPortee = reunionValide(demande) && mois.includes(demande) ? demande : null;
  const lien = (href: string) => avecReunion(href, reunionPortee);

  const liens = [
    ...LIENS.map(({ href, libelle, sansReunion }) => ({
      href: sansReunion ? href : lien(href),
      libelle,
      courant: actif(chemin, href),
    })),
    ...(estAdministrateur ? [{ href: LIEN_ADMIN.href, libelle: LIEN_ADMIN.libelle, courant: actif(chemin, LIEN_ADMIN.href) }] : []),
  ];

  // Avec « Suivi » (et « Administration » pour un administrateur), la ligne unique des écrans larges (xl) est resserrée : liens et
  // sélecteur un peu plus étroits, pour que la navigation ne repousse pas les commandes sur une seconde ligne.
  const serre = true;

  return (
    <header className="border-b border-bordure bg-fond">
      <div className="mx-auto flex w-full max-w-7xl flex-wrap items-center gap-x-4 gap-y-2 px-4 py-3 sm:px-6">
        <Link href={lien("/")} className="mr-auto block shrink-0 rounded-md md:mr-0 xl:mr-2" aria-label="SahelPredict : accueil">
          <span className="sm:hidden">
            <Logo hauteur={28} priorite={false} />
          </span>
          <span className="hidden sm:block">
            <Logo hauteur={34} priorite={false} />
          </span>
        </Link>

        <nav
          aria-label="Navigation principale"
          className="order-last hidden w-full md:flex md:items-center md:gap-1 xl:order-none xl:w-auto xl:flex-1"
        >
          <ul className="flex flex-nowrap items-center gap-1">
            {liens.map(({ href, libelle, courant }) => (
              <li key={href}>
                <Link
                  href={href}
                  aria-current={courant ? "page" : undefined}
                  className={`relative inline-flex h-10 items-center rounded-md px-3 text-sm hover:bg-surface ${
                    serre ? "xl:px-2 xl:after:inset-x-2" : ""
                  } ${
                    courant
                      ? "font-bold text-marque after:absolute after:inset-x-3 after:bottom-0.5 after:h-[3px] after:rounded-full after:bg-ocre"
                      : "text-texte"
                  }`}
                >
                  {libelle}
                </Link>
              </li>
            ))}
          </ul>
        </nav>

        <div className="hidden items-center gap-3 md:ml-auto md:flex xl:ml-0">
          <SelecteurReunion options={options} parDefaut={parDefaut} indisponible={indisponible} className={estAdministrateur ? "w-52 xl:w-40" : "w-52 xl:w-48"}
            etiquetteReduite />
          <BoutonTheme />
          <MenuCompte nom={nom} />
        </div>

        <div className="flex items-center gap-2 md:hidden">
          <BoutonTheme />
          <button
            type="button"
            aria-expanded={menuOuvert}
            aria-controls="menu-mobile"
            onClick={() => setMenuOuvert((v) => !v)}
            className="inline-flex h-10 items-center gap-2 rounded-lg border border-bordure-forte bg-surface px-3 text-sm font-bold text-texte"
          >
            {menuOuvert ? <X aria-hidden="true" className="size-5" /> : <Menu aria-hidden="true" className="size-5" />}
            Menu
          </button>
        </div>
      </div>

      {menuOuvert ? (
        <div id="menu-mobile" className="border-t border-bordure bg-fond px-4 pt-3 pb-5 md:hidden">
          <SelecteurReunion options={options} parDefaut={parDefaut} indisponible={indisponible} className="mb-3" />
          <nav aria-label="Navigation principale (menu)">
            <ul>
              {liens.map(({ href, libelle, courant }) => (
                <li key={href}>
                  <Link
                    href={href}
                    aria-current={courant ? "page" : undefined}
                    className={`flex h-12 items-center border-l-4 px-3 text-base ${
                      courant ? "border-ocre font-bold text-marque" : "border-transparent text-texte"
                    }`}
                  >
                    {libelle}
                  </Link>
                </li>
              ))}
            </ul>
          </nav>
          <div className="mt-3 border-t border-bordure pt-3">
            <p className="px-3 pb-1 text-sm text-texte-doux">{nom}</p>
            <Link href="/compte" className="flex h-12 items-center px-3 text-base">
              Mon compte
            </Link>
            <button
              type="button"
              onClick={() => void deconnecter()}
              className="flex h-12 w-full items-center px-3 text-left text-base"
            >
              Se déconnecter
            </button>
            {erreurDeconnexion ? (
              <p role="alert" className="px-3 py-2 text-sm">
                {erreurDeconnexion}
              </p>
            ) : null}
          </div>
        </div>
      ) : null}
    </header>
  );
}
