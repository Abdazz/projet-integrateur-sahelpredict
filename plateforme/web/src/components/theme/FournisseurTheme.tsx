"use client";

import { ThemeProvider } from "next-themes";
import type { ReactNode } from "react";

/** Thème clair, sombre ou du système (par défaut), mémorisé dans le navigateur. */
export function FournisseurTheme({ children }: { children: ReactNode }) {
  return (
    <ThemeProvider
      attribute="class"
      defaultTheme="system"
      enableSystem
      disableTransitionOnChange
    >
      {children}
    </ThemeProvider>
  );
}
