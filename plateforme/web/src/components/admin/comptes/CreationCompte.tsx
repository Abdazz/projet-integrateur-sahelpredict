"use client";

import { Dialog } from "@base-ui/react/dialog";
import { LoaderCircle, UserPlus } from "lucide-react";
import { useRouter } from "next/navigation";
import { useEffect, useId, useRef, useState, type FormEvent } from "react";
import { piegerTabulation } from "@/components/compte/DialogueSuppression";
import { ChampTexte } from "@/components/formulaires/ChampTexte";
import { AnnonceErreurs, useFocusPremiereErreur } from "@/components/formulaires/erreursFormulaire";
import { MessageErreur } from "@/components/formulaires/MessageErreur";
import { creerCompte, erreursCreation, type ChampCreation, type CreationCompte as Corps, type LienAcces } from "@/lib/admin/comptes";
import { PanneauLien } from "./PanneauLien";

const BOUTON =
  "inline-flex min-h-11 items-center justify-center gap-2 rounded-lg px-5 text-base font-bold focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-marque disabled:opacity-60";
const BOUTON_PRINCIPAL = `${BOUTON} bg-marque text-primary-foreground hover:opacity-90`;
const BOUTON_SECONDAIRE = `${BOUTON} border border-bordure-forte bg-fond text-texte hover:bg-surface`;

/** Choix du rôle (libellés de formulaire ; le libellé du rôle d'un compte existant vient de l'API). */
const ROLES = [
  { valeur: "utilisateur", libelle: "Utilisateur", aide: "consulte les prévisions et prépare ses sélections" },
  { valeur: "administrateur", libelle: "Administrateur", aide: "gère aussi les comptes et les publications" },
] as const;

/**
 * Bouton « Créer un compte » et sa boîte de dialogue : formulaire (courriel, nom, organisation, fonction, rôle), puis,
 * après la création, le lien d'accès affiché une seule fois. Le serveur reste juge : ses refus (409, 422) s'affichent
 * dans le formulaire, qui reste ouvert. La liste est rafraîchie dès la création.
 */
export function CreationCompte() {
  const routeur = useRouter();
  const formulaire = useRef<HTMLFormElement>(null);
  const boutonCopier = useRef<HTMLButtonElement>(null);
  const idRole = useId();
  const [ouvert, setOuvert] = useState(false);
  const [erreurs, setErreurs] = useState<Partial<Record<ChampCreation, string>>>({});
  const [messageApi, setMessageApi] = useState<string>();
  const [enCours, setEnCours] = useState(false);
  const [tentative, setTentative] = useState(0);
  const [resultat, setResultat] = useState<LienAcces | null>(null);
  useFocusPremiereErreur(formulaire, tentative);

  useEffect(() => {
    if (resultat) boutonCopier.current?.focus();
  }, [resultat]);

  function changer(o: boolean) {
    if (enCours) return;
    if (!o) {
      // Le lien n'est conservé nulle part : fermer la boîte le perd, et le formulaire revient vide.
      setErreurs({});
      setMessageApi(undefined);
      setResultat(null);
      setTentative(0);
    }
    setOuvert(o);
  }

  async function soumettre(evenement: FormEvent<HTMLFormElement>) {
    evenement.preventDefault();
    const d = new FormData(evenement.currentTarget);
    const texte = (n: string) => String(d.get(n) ?? "");
    const corps: Corps = {
      courriel: texte("courriel"),
      nom: texte("nom"),
      organisation: texte("organisation"),
      fonction: texte("fonction"),
      role: texte("role") === "administrateur" ? "administrateur" : "utilisateur",
    };
    const prochaines = erreursCreation(corps);
    setErreurs(prochaines);
    setMessageApi(undefined);
    if (Object.keys(prochaines).length > 0) {
      setTentative((t) => t + 1);
      return;
    }
    setEnCours(true);
    const r = await creerCompte(corps);
    setEnCours(false);
    if (r.ok) {
      setResultat(r.lien);
      routeur.refresh();
    } else {
      setMessageApi(r.message);
    }
  }

  return (
    <>
      <button type="button" onClick={() => changer(true)} className={BOUTON_PRINCIPAL}>
        <UserPlus aria-hidden="true" className="size-5" />
        Créer un compte
      </button>
      <Dialog.Root open={ouvert} onOpenChange={changer}>
        <Dialog.Portal>
          <Dialog.Backdrop className="fixed inset-0 z-40 bg-black/50" />
          <Dialog.Popup
            onKeyDown={piegerTabulation}
            className="fixed top-1/2 left-1/2 z-50 max-h-[calc(100dvh-2rem)] w-[calc(100vw-2rem)] max-w-lg -translate-x-1/2 -translate-y-1/2 space-y-4 overflow-y-auto rounded-lg border border-bordure bg-fond p-6 text-texte shadow-xl"
          >
            {resultat ? (
              <>
                <Dialog.Title className="text-xl font-bold break-words">Compte créé pour {resultat.compte.nom}</Dialog.Title>
                <Dialog.Description className="text-base leading-7 break-words">
                  Le compte {resultat.compte.courriel} est actif (rôle&nbsp;: {resultat.compte.role_libelle}). La personne
                  choisira son mot de passe en ouvrant le lien ci-dessous.
                </Dialog.Description>
                <PanneauLien resultat={resultat} refCopier={boutonCopier} />
                <div className="flex justify-end">
                  <Dialog.Close className={BOUTON_SECONDAIRE}>Fermer</Dialog.Close>
                </div>
              </>
            ) : (
              <>
                <Dialog.Title className="text-xl font-bold">Créer un compte</Dialog.Title>
                <Dialog.Description className="text-base leading-7">
                  Le compte est actif dès sa création. Un lien personnel, valable 72&nbsp;heures, s&apos;affichera
                  ensuite&nbsp;: la personne s&apos;en servira pour choisir son mot de passe.
                </Dialog.Description>
                <form ref={formulaire} onSubmit={soumettre} noValidate className="space-y-4">
                  <AnnonceErreurs nombre={Object.values(erreurs).filter(Boolean).length} />
                  <MessageErreur>{messageApi}</MessageErreur>
                  <p className="text-sm text-texte-doux">Tous les champs sont obligatoires.</p>
                  <ChampTexte
                    label="Adresse de courriel"
                    name="courriel"
                    type="email"
                    autoComplete="off"
                    inputMode="email"
                    autoCapitalize="none"
                    spellCheck={false}
                    required
                    maxLength={254}
                    erreur={erreurs.courriel}
                  />
                  <ChampTexte label="Nom et prénom" name="nom" autoComplete="off" required maxLength={200} erreur={erreurs.nom} />
                  <div className="grid gap-4 sm:grid-cols-2">
                    <ChampTexte
                      label="Organisation"
                      name="organisation"
                      autoComplete="off"
                      required
                      maxLength={200}
                      erreur={erreurs.organisation}
                    />
                    <ChampTexte label="Fonction" name="fonction" autoComplete="off" required maxLength={200} erreur={erreurs.fonction} />
                  </div>
                  <fieldset role="radiogroup" aria-labelledby={idRole} className="space-y-2">
                    <legend id={idRole} className="text-sm font-bold">
                      Rôle
                    </legend>
                    {ROLES.map((r) => (
                      <label key={r.valeur} className="flex min-h-11 cursor-pointer items-start gap-3 rounded-lg border border-bordure px-3 py-2.5">
                        <input
                          type="radio"
                          name="role"
                          value={r.valeur}
                          defaultChecked={r.valeur === "utilisateur"}
                          className="mt-1 size-4 accent-marque focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-marque"
                        />
                        <span className="text-base leading-6">
                          <span className="font-bold">{r.libelle}</span>
                          <span className="text-texte-doux">&nbsp;: {r.aide}</span>
                        </span>
                      </label>
                    ))}
                  </fieldset>
                  <div className="flex flex-wrap justify-end gap-3">
                    <Dialog.Close disabled={enCours} className={BOUTON_SECONDAIRE}>
                      Annuler
                    </Dialog.Close>
                    <button type="submit" disabled={enCours} aria-busy={enCours} className={BOUTON_PRINCIPAL}>
                      {enCours ? <LoaderCircle aria-hidden="true" className="size-4 animate-spin" /> : null}
                      Créer le compte
                    </button>
                  </div>
                </form>
              </>
            )}
          </Dialog.Popup>
        </Dialog.Portal>
      </Dialog.Root>
    </>
  );
}
