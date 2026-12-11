import type { Metadata } from "next";
import type { ReactNode } from "react";
import localFont from "next/font/local";
import { cookies } from "next/headers";
import { FournisseurTheme } from "@/components/theme/FournisseurTheme";
import { COOKIE_SESSION } from "@/lib/acces";
import "./globals.css";

// Noto Sans (licence OFL, src/fonts/OFL.txt) : fichiers locaux, aucun accès réseau à la construction.
const notoSans = localFont({
  variable: "--font-noto-sans",
  display: "swap",
  src: [
    { path: "../fonts/NotoSans-Regular.ttf", weight: "400", style: "normal" },
    { path: "../fonts/NotoSans-Bold.ttf", weight: "700", style: "normal" },
  ],
});

/**
 * Initialisation du thème avant le premier affichage (évite l'éclair de mode clair).
 * Même règle que next-themes : choix mémorisé (« theme »), sinon préférence du système.
 */
const SCRIPT_THEME = `(function(){try{var t=localStorage.getItem("theme");var d=t==="dark"||((!t||t==="system")&&window.matchMedia("(prefers-color-scheme: dark)").matches);var r=document.documentElement;r.classList.toggle("dark",d);r.style.colorScheme=d?"dark":"light";}catch(e){}})();`;

export const metadata: Metadata = {
  title: {
    default: "SahelPredict",
    template: "%s | SahelPredict",
  },
  description:
    "Prévision à trois et quatre mois des prix du mil, du sorgho et du maïs sur les marchés du Burkina Faso.",
};

export default async function RootLayout({ children }: { children: ReactNode }) {
  // Le cookie de session est HttpOnly : seul le serveur peut savoir si une session existe.
  const connecte = (await cookies()).has(COOKIE_SESSION);
  return (
    <html lang="fr" className={`${notoSans.variable} h-full antialiased`} suppressHydrationWarning>
      <head>
        <script dangerouslySetInnerHTML={{ __html: SCRIPT_THEME }} />
      </head>
      <body className="flex min-h-full flex-col">
        <FournisseurTheme connecte={connecte}>{children}</FournisseurTheme>
      </body>
    </html>
  );
}
