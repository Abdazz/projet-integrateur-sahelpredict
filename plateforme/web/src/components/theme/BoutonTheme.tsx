"use client";

import { useTheme } from "next-themes";
import { useSyncExternalStore } from "react";
import { apiClient } from "@/lib/api/client";
import { useConnecte } from "./FournisseurTheme";

const sAbonner = () => () => {};

/** Vrai seulement une fois monté dans le navigateur (le thème du système est inconnu du serveur). */
function useMonte(): boolean {
  return useSyncExternalStore(
    sAbonner,
    () => true,
    () => false,
  );
}

/**
 * Bascule clair/sombre. Le nom accessible dit ce que le bouton fera.
 * Le choix est enregistré dans le profil seulement si une session existe : `connecte`
 * vient du serveur (cookie HttpOnly lu par le layout) ; sans prop, la valeur du fournisseur.
 */
export function BoutonTheme({ connecte }: { connecte?: boolean }) {
  const sessionFournisseur = useConnecte();
  const avecSession = connecte ?? sessionFournisseur;
  const { resolvedTheme, setTheme } = useTheme();
  const monte = useMonte();
  const sombre = monte && resolvedTheme === "dark";

  function basculer() {
    const suivant = sombre ? "light" : "dark";
    setTheme(suivant);
    if (!avecSession) return;
    void Promise.resolve(
      apiClient.PATCH("/api/v1/moi", {
        body: { theme: suivant === "dark" ? "sombre" : "clair" },
      }),
    ).catch(() => {
      // API indisponible : le choix reste local.
    });
  }

  const libelle = !monte
    ? "Changer de thème"
    : sombre
      ? "Passer en mode clair"
      : "Passer en mode sombre";

  return (
    <button
      type="button"
      onClick={basculer}
      aria-label={libelle}
      title={libelle}
      className="inline-flex size-10 items-center justify-center rounded-lg border border-bordure-forte bg-surface text-lg text-texte transition-colors hover:bg-fond focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-marque"
    >
      <span aria-hidden="true">{sombre ? "☀" : "☾"}</span>
    </button>
  );
}
