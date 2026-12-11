"use client";

import { ThemeProvider } from "next-themes";
import { createContext, useContext, type ReactNode } from "react";

const ContexteSession = createContext(false);

/** Vrai si une session existe (calculé sur le serveur d'après le cookie `sp_session`). */
export function useConnecte(): boolean {
  return useContext(ContexteSession);
}

/** Thème clair, sombre ou du système (par défaut), mémorisé dans le navigateur. */
export function FournisseurTheme({
  children,
  connecte = false,
}: {
  children: ReactNode;
  connecte?: boolean;
}) {
  return (
    <ContexteSession.Provider value={connecte}>
      <ThemeProvider
        attribute="class"
        defaultTheme="system"
        enableSystem
        disableTransitionOnChange
        // Le script d'initialisation est rendu par le layout racine (serveur) : celui de next-themes
        // déclenche, côté client, l'avertissement React 19 « script tag » et la surcouche d'erreur en dev.
        scriptProps={{ type: "application/json" }}
      >
        {children}
      </ThemeProvider>
    </ContexteSession.Provider>
  );
}
