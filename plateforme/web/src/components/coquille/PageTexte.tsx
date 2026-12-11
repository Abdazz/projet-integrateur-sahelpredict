import type { ReactNode } from "react";

/** Cadre d'une page de texte long (pages légales) : titre, chapeau et colonne de lecture de 65 caractères environ. */
export function PageTexte({
  titre,
  chapeau,
  children,
}: {
  titre: string;
  chapeau?: ReactNode;
  children: ReactNode;
}) {
  return (
    <article className="max-w-[68ch] space-y-8">
      <header className="space-y-3">
        <h1 className="text-3xl leading-tight font-bold tracking-tight md:text-4xl">{titre}</h1>
        {chapeau ? <div className="text-base leading-7 text-texte-doux">{chapeau}</div> : null}
      </header>
      {children}
    </article>
  );
}

export function SectionTexte({ titre, children }: { titre: string; children: ReactNode }) {
  return (
    <section className="space-y-3">
      <h2 className="text-xl leading-snug font-bold">{titre}</h2>
      <div className="space-y-3 text-base leading-7">{children}</div>
    </section>
  );
}

/** Encadré de mise en garde (démonstration, durées à valider) : bordure ocre, texte en couleur normale. */
export function Encadre({ children }: { children: ReactNode }) {
  return (
    <p className="rounded-lg border border-bordure border-l-[6px] border-l-ocre bg-surface px-4 py-3 text-base leading-7 font-bold">
      {children}
    </p>
  );
}
