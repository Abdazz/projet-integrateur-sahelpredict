"use client";

import { LoaderCircle } from "lucide-react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useTheme } from "next-themes";
import { useRef, useState, useSyncExternalStore, type FormEvent, type ReactNode } from "react";
import { ChampMotDePasse, ChampTexte } from "@/components/formulaires/ChampTexte";
import { AnnonceErreurs, useFocusPremiereErreur } from "@/components/formulaires/erreursFormulaire";
import { MessageConfirmation, MessageErreur } from "@/components/formulaires/MessageErreur";
import { apiClient } from "@/lib/api/client";
import { MESSAGE_RESEAU } from "@/lib/api/erreurs";
import { messageReponse } from "@/lib/api/messages";
import type { components } from "@/lib/api/types";
import { erreurMotDePasseNouveau, erreurObligatoire } from "@/lib/validation";
import { DialogueSuppression } from "./DialogueSuppression";

type Compte = components["schemas"]["CompteSortie"];

const BOUTON =
  "inline-flex h-11 items-center justify-center gap-2 rounded-lg px-5 text-base font-bold focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-marque disabled:opacity-60";
const BOUTON_PRINCIPAL = `${BOUTON} bg-marque text-primary-foreground hover:opacity-90`;
const BOUTON_SECONDAIRE = `${BOUTON} border border-bordure-forte bg-fond text-texte hover:bg-surface`;

function Bloc({ id, titre, children }: { id: string; titre: string; children: ReactNode }) {
  return (
    <section aria-labelledby={id} className="max-w-2xl space-y-4 rounded-lg border border-bordure p-5 sm:p-6">
      <h2 id={id} className="text-xl font-bold">
        {titre}
      </h2>
      {children}
    </section>
  );
}

const sAbonner = () => () => {};
const useMonte = () => useSyncExternalStore(sAbonner, () => true, () => false);

/** Profil (nom, organisation, fonction : seuls champs modifiables de l'API). */
function FormulaireProfil({ compte }: { compte: Compte }) {
  const routeur = useRouter();
  const formulaire = useRef<HTMLFormElement>(null);
  const [erreurs, setErreurs] = useState<Record<string, string | undefined>>({});
  const [message, setMessage] = useState<string>();
  const [ok, setOk] = useState(false);
  const [enCours, setEnCours] = useState(false);
  const [tentative, setTentative] = useState(0);
  useFocusPremiereErreur(formulaire, tentative);

  async function soumettre(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    const d = new FormData(e.currentTarget);
    const valeurs = {
      nom: String(d.get("nom") ?? "").trim(),
      organisation: String(d.get("organisation") ?? "").trim(),
      fonction: String(d.get("fonction") ?? "").trim(),
    };
    const prochaines = {
      nom: erreurObligatoire(valeurs.nom),
      organisation: erreurObligatoire(valeurs.organisation),
      fonction: erreurObligatoire(valeurs.fonction),
    };
    setErreurs(prochaines);
    setMessage(undefined);
    setOk(false);
    if (Object.values(prochaines).some(Boolean)) {
      setTentative((t) => t + 1);
      return;
    }
    setEnCours(true);
    try {
      const { response, error } = await apiClient.PATCH("/api/v1/moi", { body: valeurs });
      if (response.ok) {
        setOk(true);
        routeur.refresh(); // le nom affiché dans l'en-tête vient du serveur
      } else setMessage(messageReponse(response.status, error));
    } catch {
      setMessage(MESSAGE_RESEAU);
    }
    setEnCours(false);
  }

  return (
    <Bloc id="profil" titre="Mes informations">
      <form ref={formulaire} onSubmit={soumettre} noValidate className="space-y-4">
        <AnnonceErreurs nombre={Object.values(erreurs).filter(Boolean).length} />
        <MessageErreur>{message}</MessageErreur>
        {ok ? <MessageConfirmation titre="Informations enregistrées" /> : null}
        <ChampTexte label="Nom" name="nom" defaultValue={compte.nom} autoComplete="name" required erreur={erreurs.nom} />
        <ChampTexte
          label="Organisation"
          name="organisation"
          defaultValue={compte.organisation}
          autoComplete="organization"
          required
          erreur={erreurs.organisation}
        />
        <ChampTexte
          label="Fonction"
          name="fonction"
          defaultValue={compte.fonction}
          autoComplete="organization-title"
          required
          erreur={erreurs.fonction}
        />
        <ChampTexte
          label="Adresse de courriel"
          name="courriel"
          value={compte.courriel}
          readOnly
          aide="L'adresse de connexion ne peut pas être modifiée ici."
        />
        <button type="submit" disabled={enCours} aria-busy={enCours} className={BOUTON_PRINCIPAL}>
          {enCours ? <LoaderCircle aria-hidden="true" className="size-4 animate-spin" /> : null}
          {enCours ? "Enregistrement…" : "Enregistrer"}
        </button>
      </form>
    </Bloc>
  );
}

const THEMES = [
  { valeur: "system", api: "systeme", libelle: "Système" },
  { valeur: "light", api: "clair", libelle: "Clair" },
  { valeur: "dark", api: "sombre", libelle: "Sombre" },
] as const;

/** Thème : appliqué tout de suite (next-themes) puis enregistré dans le profil. */
function ChoixTheme() {
  const { theme, setTheme } = useTheme();
  const monte = useMonte();
  const [message, setMessage] = useState<string>();
  const courant = monte ? (theme ?? "system") : "system";

  async function choisir(t: (typeof THEMES)[number]) {
    setTheme(t.valeur);
    setMessage(undefined);
    try {
      const { response } = await apiClient.PATCH("/api/v1/moi", { body: { theme: t.api } });
      if (!response.ok) setMessage("Le thème est appliqué sur cet appareil, mais n'a pas pu être enregistré dans votre profil.");
    } catch {
      setMessage("Le thème est appliqué sur cet appareil, mais n'a pas pu être enregistré dans votre profil.");
    }
  }

  return (
    <Bloc id="theme" titre="Thème">
      <fieldset className="space-y-2">
        <legend className="mb-2 text-base">Choisissez l&apos;apparence de la plateforme.</legend>
        <div className="flex flex-wrap gap-3">
          {THEMES.map((t) => (
            <label
              key={t.valeur}
              className={`flex h-11 cursor-pointer items-center gap-2 rounded-lg border px-4 text-base has-focus-visible:outline-2 has-focus-visible:outline-offset-2 has-focus-visible:outline-marque ${
                courant === t.valeur ? "border-marque bg-surface font-bold" : "border-bordure-forte"
              }`}
            >
              <input
                type="radio"
                name="theme"
                value={t.valeur}
                checked={courant === t.valeur}
                onChange={() => void choisir(t)}
                className="size-4 accent-marque"
              />
              {t.libelle}
            </label>
          ))}
        </div>
      </fieldset>
      <div role="status" aria-live="polite">
        {message ? <p className="text-sm font-medium">{message}</p> : null}
      </div>
    </Bloc>
  );
}

function FormulaireMotDePasse() {
  const formulaire = useRef<HTMLFormElement>(null);
  const [erreurs, setErreurs] = useState<Record<string, string | undefined>>({});
  const [message, setMessage] = useState<string>();
  const [ok, setOk] = useState(false);
  const [enCours, setEnCours] = useState(false);
  const [tentative, setTentative] = useState(0);
  useFocusPremiereErreur(formulaire, tentative);

  async function soumettre(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    const f = e.currentTarget;
    const d = new FormData(f);
    const actuel = String(d.get("actuel") ?? "");
    const nouveau = String(d.get("nouveau") ?? "");
    const confirmation = String(d.get("confirmation") ?? "");
    const prochaines = {
      actuel: actuel === "" ? "Renseignez votre mot de passe actuel." : undefined,
      nouveau: erreurMotDePasseNouveau(nouveau),
      confirmation: confirmation !== nouveau ? "Les deux mots de passe ne sont pas identiques." : undefined,
    };
    setErreurs(prochaines);
    setMessage(undefined);
    setOk(false);
    if (Object.values(prochaines).some(Boolean)) {
      setTentative((t) => t + 1);
      return;
    }
    setEnCours(true);
    try {
      const { response, error } = await apiClient.POST("/api/v1/moi/mot-de-passe", { body: { actuel, nouveau } });
      if (response.ok) {
        setOk(true);
        f.reset();
      } else {
        setMessage(messageReponse(response.status, error));
      }
    } catch {
      setMessage(MESSAGE_RESEAU);
    }
    setEnCours(false);
  }

  return (
    <Bloc id="mot-de-passe" titre="Changer de mot de passe">
      <form ref={formulaire} onSubmit={soumettre} noValidate className="space-y-4">
        <AnnonceErreurs nombre={Object.values(erreurs).filter(Boolean).length} />
        <MessageErreur>{message}</MessageErreur>
        {ok ? (
          <MessageConfirmation titre="Mot de passe modifié">
            <p>Vos sessions ouvertes sur les autres appareils ont été fermées. Cette session reste ouverte.</p>
          </MessageConfirmation>
        ) : null}
        <ChampMotDePasse label="Mot de passe actuel" name="actuel" autoComplete="current-password" required erreur={erreurs.actuel} />
        <ChampMotDePasse
          label="Nouveau mot de passe"
          name="nouveau"
          autoComplete="new-password"
          required
          aide="12 caractères au minimum."
          erreur={erreurs.nouveau}
        />
        <ChampMotDePasse
          label="Confirmer le nouveau mot de passe"
          name="confirmation"
          autoComplete="new-password"
          required
          erreur={erreurs.confirmation}
        />
        <button type="submit" disabled={enCours} aria-busy={enCours} className={BOUTON_PRINCIPAL}>
          {enCours ? <LoaderCircle aria-hidden="true" className="size-4 animate-spin" /> : null}
          {enCours ? "Modification…" : "Changer le mot de passe"}
        </button>
      </form>
    </Bloc>
  );
}

function Sessions() {
  const [enCours, setEnCours] = useState(false);
  const [message, setMessage] = useState<string>();

  async function deconnecterPartout() {
    setEnCours(true);
    setMessage(undefined);
    let ok = false;
    try {
      const { response } = await apiClient.POST("/api/v1/auth/deconnexion-partout");
      ok = response.ok;
    } catch {
      ok = false;
    }
    if (!ok) {
      setMessage("La déconnexion a échoué. Réessayez dans un instant.");
      setEnCours(false);
      return;
    }
    window.location.assign(new URL("/connexion", window.location.origin).href);
  }

  return (
    <Bloc id="sessions" titre="Sessions">
      <p className="text-base leading-7">
        Fermez toutes vos sessions, y compris celle-ci, si vous avez utilisé un appareil partagé ou perdu un appareil.
        Vous devrez vous reconnecter.
      </p>
      <MessageErreur>{message}</MessageErreur>
      <button type="button" onClick={() => void deconnecterPartout()} disabled={enCours} aria-busy={enCours} className={BOUTON_SECONDAIRE}>
        {enCours ? <LoaderCircle aria-hidden="true" className="size-4 animate-spin" /> : null}
        Se déconnecter de tous les appareils
      </button>
    </Bloc>
  );
}

function Suppression() {
  const [ouvert, setOuvert] = useState(false);
  const [demandee, setDemandee] = useState(false);
  return (
    <Bloc id="suppression" titre="Supprimer mon compte">
      <p className="text-base leading-7">
        La suppression est traitée par un administrateur. Elle efface votre compte et vos données personnelles, selon
        la durée indiquée dans la{" "}
        <Link href="/confidentialite" className="font-bold text-marque underline underline-offset-4">
          politique de confidentialité
        </Link>
        .
      </p>
      {demandee ? (
        <MessageConfirmation titre="Demande de suppression enregistrée">
          <p>Un administrateur supprimera votre compte. En attendant, vous pouvez continuer à utiliser SahelPredict.</p>
        </MessageConfirmation>
      ) : null}
      <button type="button" onClick={() => setOuvert(true)} disabled={demandee} className={BOUTON_SECONDAIRE}>
        {demandee ? "Demande de suppression envoyée" : "Demander la suppression de mon compte"}
      </button>
      <DialogueSuppression open={ouvert} onOpenChange={setOuvert} onConfirmee={() => setDemandee(true)} />
    </Bloc>
  );
}

export function CompteContenu({ compte }: { compte: Compte }) {
  return (
    <div className="space-y-6">
      <FormulaireProfil compte={compte} />
      <ChoixTheme />
      <FormulaireMotDePasse />
      <Sessions />
      <Suppression />
    </div>
  );
}
