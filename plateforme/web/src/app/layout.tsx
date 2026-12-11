import type { Metadata } from "next";
import type { ReactNode } from "react";
import { Noto_Sans } from "next/font/google";
import { FournisseurTheme } from "@/components/theme/FournisseurTheme";
import "./globals.css";

// Police auto-hébergée par next/font (aucun appel à Google au chargement des pages).
const notoSans = Noto_Sans({
  variable: "--font-noto-sans",
  subsets: ["latin", "latin-ext"],
  display: "swap",
});

export const metadata: Metadata = {
  title: {
    default: "SahelPredict",
    template: "%s | SahelPredict",
  },
  description:
    "Prévision à trois et quatre mois des prix du mil, du sorgho et du maïs sur les marchés du Burkina Faso.",
};

export default function RootLayout({ children }: { children: ReactNode }) {
  return (
    <html lang="fr" className={`${notoSans.variable} h-full antialiased`} suppressHydrationWarning>
      <body className="flex min-h-full flex-col">
        <FournisseurTheme>{children}</FournisseurTheme>
      </body>
    </html>
  );
}
