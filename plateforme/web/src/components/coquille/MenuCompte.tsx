"use client";

import { ChevronDown, CircleUser, LogOut } from "lucide-react";
import Link from "next/link";
import { useEffect, useId, useRef, useState } from "react";
import { apiClient } from "@/lib/api/client";

/** Se déconnecte (POST, l'en-tête Origin est envoyé par le navigateur) puis recharge vers /connexion. */
export async function seDeconnecter(): Promise<void> {
  try {
    await apiClient.POST("/api/v1/auth/deconnexion");
  } catch {
    // Même si l'API ne répond pas, on quitte la page : la session expirera d'elle-même.
  }
  // Navigation complète voulue : elle vide l'état du client avec la session.
  // eslint-disable-next-line @next/next/no-location-assign-relative-destination
  window.location.assign("/connexion");
}

/** Menu du compte (écrans larges) : « Mon compte » et « Se déconnecter ». */
export function MenuCompte({ nom }: { nom: string }) {
  const [ouvert, setOuvert] = useState(false);
  const racine = useRef<HTMLDivElement>(null);
  const idPanneau = useId();

  useEffect(() => {
    if (!ouvert) return;
    function surClic(e: MouseEvent) {
      if (racine.current && !racine.current.contains(e.target as Node)) setOuvert(false);
    }
    function surTouche(e: KeyboardEvent) {
      if (e.key === "Escape") {
        setOuvert(false);
        racine.current?.querySelector("button")?.focus();
      }
    }
    document.addEventListener("mousedown", surClic);
    document.addEventListener("keydown", surTouche);
    return () => {
      document.removeEventListener("mousedown", surClic);
      document.removeEventListener("keydown", surTouche);
    };
  }, [ouvert]);

  return (
    <div
      ref={racine}
      className="relative"
      onBlur={(e) => {
        if (!e.currentTarget.contains(e.relatedTarget)) setOuvert(false);
      }}
    >
      <button
        type="button"
        aria-expanded={ouvert}
        aria-controls={idPanneau}
        onClick={() => setOuvert((v) => !v)}
        className="inline-flex h-10 max-w-40 items-center gap-2 rounded-lg border border-bordure-forte bg-surface px-3 text-sm font-bold text-texte hover:bg-fond"
      >
        <CircleUser aria-hidden="true" className="size-5 shrink-0" />
        <span className="truncate">{nom}</span>
        <ChevronDown aria-hidden="true" className="size-4 shrink-0 text-texte-doux" />
      </button>
      {ouvert ? (
        <div
          id={idPanneau}
          className="absolute right-0 z-30 mt-2 w-56 rounded-lg border border-bordure bg-fond p-1 shadow-lg"
        >
          <Link
            href="/compte"
            onClick={() => setOuvert(false)}
            className="flex h-10 items-center rounded-md px-3 text-sm hover:bg-surface"
          >
            Mon compte
          </Link>
          <button
            type="button"
            onClick={() => void seDeconnecter()}
            className="flex h-10 w-full items-center gap-2 rounded-md px-3 text-left text-sm hover:bg-surface"
          >
            <LogOut aria-hidden="true" className="size-4" />
            Se déconnecter
          </button>
        </div>
      ) : null}
    </div>
  );
}
