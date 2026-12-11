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
      <body className="flex min-h-full flex-col">
        <FournisseurTheme connecte={connecte}>{children}</FournisseurTheme>
      </body>
    </html>
  );
}
