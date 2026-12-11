"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";

const ENTREES = [
  { href: "/admin", libelle: "Vue d'ensemble" },
  { href: "/admin/comptes", libelle: "Comptes" },
  { href: "/admin/publications", libelle: "Publications" },
  { href: "/admin/surveillance", libelle: "Surveillance" },
  { href: "/admin/journal", libelle: "Journal" },
] as const;

function actif(chemin: string, href: string): boolean {
  return href === "/admin" ? chemin === "/admin" : chemin === href || chemin.startsWith(`${href}/`);
}

/**
 * Navigation de l'espace d'administration. Sous 640 px, la liste défile horizontalement dans son propre
 * conteneur (jamais la page), avec une marge qui garde le contour de focus visible ; au-delà, elle tient
 * sur une ligne et passe à la ligne si besoin.
 */
export function NavigationAdmin() {
  const chemin = usePathname();
  return (
    <nav aria-label="Administration" className="-mx-4 min-w-0 overflow-x-auto border-b border-bordure px-4 sm:mx-0 sm:overflow-visible sm:px-0">
      <ul className="flex w-max gap-1 pt-1 pb-1 sm:w-auto sm:flex-wrap sm:pb-0">
        {ENTREES.map(({ href, libelle }) => {
          const courant = actif(chemin, href);
          return (
            <li key={href} className="shrink-0">
              <Link
                href={href}
                aria-current={courant ? "page" : undefined}
                className={`relative inline-flex h-11 items-center rounded-t-md px-3 text-sm whitespace-nowrap hover:bg-surface ${
                  courant
                    ? "font-bold text-marque after:absolute after:inset-x-3 after:bottom-0 after:h-[3px] after:rounded-full after:bg-ocre"
                    : "text-texte"
                }`}
              >
                {libelle}
              </Link>
            </li>
          );
        })}
      </ul>
    </nav>
  );
}
