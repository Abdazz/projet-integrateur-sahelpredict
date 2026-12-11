"use client";

import { Eye, EyeOff } from "lucide-react";
import { useId, useState, type ComponentProps, type ReactNode } from "react";

type PropsCommunes = {
  label: string;
  /** Message d'erreur du champ : relié par aria-describedby, aria-invalid passe à « true ». */
  erreur?: string;
  /** Consigne affichée sous le champ (format attendu, longueur minimale). */
  aide?: string;
  /** Élément placé à droite, dans le cadre du champ (bouton « Afficher »). */
  fin?: ReactNode;
};

type PropsInput = PropsCommunes & { multiligne?: false } & Omit<ComponentProps<"input">, "id">;
type PropsTextarea = PropsCommunes & { multiligne: true } & Omit<ComponentProps<"textarea">, "id">;

const CADRE =
  "block w-full rounded-lg border bg-fond px-3 text-base text-texte placeholder:text-texte-doux/70 " +
  "transition-colors focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-marque " +
  "disabled:opacity-60";

/** Champ de formulaire : libellé toujours visible, aide et erreur reliées au champ. */
export function ChampTexte(props: PropsInput | PropsTextarea) {
  const { label, erreur, aide, fin, multiligne, ...reste } = props;
  const id = useId();
  const idAide = `${id}-aide`;
  const idErreur = `${id}-erreur`;
  const decrit = [aide ? idAide : null, erreur ? idErreur : null].filter(Boolean).join(" ") || undefined;
  const bordure = erreur ? "border-donnee-alerte" : "border-bordure-forte";

  const communs = {
    id,
    "aria-describedby": decrit,
    "aria-invalid": erreur ? (true as const) : undefined,
  };

  return (
    <div className="space-y-1.5">
      <label htmlFor={id} className="block text-sm font-bold text-texte">
        {label}
      </label>
      <div className="relative">
        {multiligne ? (
          <textarea
            {...(reste as ComponentProps<"textarea">)}
            {...communs}
            className={`${CADRE} ${bordure} min-h-28 resize-y py-2.5 leading-6`}
          />
        ) : (
          <input
            {...(reste as ComponentProps<"input">)}
            {...communs}
            className={`${CADRE} ${bordure} h-11 ${fin ? "pr-12" : ""}`}
          />
        )}
        {fin ? <div className="absolute inset-y-0 right-1 flex items-center">{fin}</div> : null}
      </div>
      {aide ? (
        <p id={idAide} className="text-sm text-texte-doux">
          {aide}
        </p>
      ) : null}
      {erreur ? (
        <p id={idErreur} className="text-sm font-medium text-donnee-alerte">
          {erreur}
        </p>
      ) : null}
    </div>
  );
}

/** Champ de mot de passe avec bouton Afficher / Masquer (le nom accessible dit l'action). */
export function ChampMotDePasse(props: Omit<PropsInput, "type" | "fin" | "multiligne">) {
  const [visible, setVisible] = useState(false);
  const Icone = visible ? EyeOff : Eye;
  return (
    <ChampTexte
      {...props}
      type={visible ? "text" : "password"}
      fin={
        <button
          type="button"
          onClick={() => setVisible((v) => !v)}
          aria-label={visible ? "Masquer le mot de passe" : "Afficher le mot de passe"}
          title={visible ? "Masquer le mot de passe" : "Afficher le mot de passe"}
          className="inline-flex size-9 items-center justify-center rounded-md text-texte-doux transition-colors hover:bg-surface hover:text-texte focus-visible:outline-2 focus-visible:outline-offset-0 focus-visible:outline-marque"
        >
          <Icone aria-hidden="true" className="size-5" />
        </button>
      }
    />
  );
}
