import { LoaderCircle } from "lucide-react";
import Link from "next/link";
import type { ComponentProps, ReactNode } from "react";
import { Button } from "@/components/ui/button";

/** Lien textuel de la marque, soulignement permanent (le lien ne repose pas sur la couleur seule). */
export function LienTexte({ className = "", ...props }: ComponentProps<typeof Link>) {
  return (
    <Link
      {...props}
      className={`rounded-sm font-medium text-marque underline underline-offset-4 hover:decoration-2 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-marque ${className}`}
    />
  );
}

/** Bouton principal du formulaire : pleine largeur, état d'envoi visible et annoncé. */
export function BoutonEnvoi({
  enCours,
  libelle,
  libelleEnCours,
}: {
  enCours: boolean;
  libelle: string;
  libelleEnCours: string;
}) {
  return (
    <Button type="submit" size="lg" disabled={enCours} aria-busy={enCours} className="h-11 w-full text-base font-semibold">
      {enCours ? <LoaderCircle aria-hidden="true" className="size-4 animate-spin" /> : null}
      {enCours ? libelleEnCours : libelle}
    </Button>
  );
}

/** Titre de page et chapeau : le h1 de chaque écran d'accès. */
export function EnteteAcces({ titre, children }: { titre: string; children?: ReactNode }) {
  return (
    <header className="space-y-3">
      <h1 className="text-2xl font-bold tracking-tight sm:text-3xl text-texte">{titre}</h1>
      {children ? <div className="text-base leading-7 text-texte-doux">{children}</div> : null}
    </header>
  );
}
