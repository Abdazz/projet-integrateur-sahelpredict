"use client";

import { LoaderCircle } from "lucide-react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useTheme } from "next-themes";
import { useEffect, useId, useRef, useState, useSyncExternalStore, type FormEvent, type ReactNode } from "react";
import { ChampMotDePasse, ChampTexte } from "@/components/formulaires/ChampTexte";
import { AnnonceErreurs, useFocusPremiereErreur } from "@/components/formulaires/erreursFormulaire";
import { MessageConfirmation, MessageErreur } from "@/components/formulaires/MessageErreur";
import { apiClient } from "@/lib/api/client";
import { MESSAGE_RESEAU } from "@/lib/api/erreurs";
import { messageReponse } from "@/lib/api/messages";
import type { components } from "@/lib/api/types";
import { changerSuivi } from "@/lib/favoris";
import { erreurMotDePasseNouveau, erreurObligatoire } from "@/lib/validation";
import { DialogueSuppression } from "./DialogueSuppression";

type Compte = components["schemas"]["CompteSortie"];
type Favori = components["schemas"]["FavoriSortie"];

const NBSP = "\u00a0";

const BOUTON =
  "inline-flex h-11 items-center justify-center gap-2 rounded-lg px-5 text-base font-bold focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-marque disabled:opacity-60";
const BOUTON_PRINCIPAL = `${BOUTON} bg-marque text-primary-foreground hover:opacity-90`;
const BOUTON_SECONDAIRE = `${BOUTON} border border-bordure-forte bg-fond text-texte hover:bg-surface`;

/** `id` : identifiant du titre ; `ancre` : identifiant de la section, cible d'un lien (`/compte#notifications`). */
function Bloc({ id, ancre, titre, children }: { id: string; ancre?: string; titre: string; children: ReactNode }) {
  return (
    <section id={ancre} aria-labelledby={id} className="max-w-2xl space-y-4 rounded-lg border border-bordure p-5 sm:p-6">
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

/**
 * Préférence « courriel à chaque publication » (désactivée par défaut : consentement explicite) : bascule optimiste,
 * annulée si l'API refuse (message de l'API en alerte).
 */
function PreferenceNotifications({ compte, courrielsActifs }: { compte: Compte; courrielsActifs: boolean }) {
  const routeur = useRouter();
  const id = useId();
  const [active, setActive] = useState(compte.notifications_publication);
  const [recue, setRecue] = useState(compte.notifications_publication);
  if (compte.notifications_publication !== recue) {
    setRecue(compte.notifications_publication);
    setActive(compte.notifications_publication);
  }
  const [erreur, setErreur] = useState<string>();
  const [confirmation, setConfirmation] = useState<string>();
  const [enCours, setEnCours] = useState(false);

  async function changer(valeur: boolean) {
    if (enCours) return;
    setActive(valeur);
    setEnCours(true);
    setErreur(undefined);
    setConfirmation(undefined);
    let message: string | null = null;
    try {
      const { response, error } = await apiClient.PATCH("/api/v1/moi", { body: { notifications_publication: valeur } });
      if (!response.ok) message = messageReponse(response.status, error);
    } catch {
      message = MESSAGE_RESEAU;
    }
    if (message === null) {
      setConfirmation(
        valeur
          ? `Vous recevrez un courriel à chaque publication, à l'adresse ${compte.courriel}.`
          : "Vous ne recevrez plus de courriel à chaque publication.",
      );
      routeur.refresh();
    } else {
      setActive(!valeur);
      setErreur(message);
    }
    setEnCours(false);
  }

  return (
    <div className="space-y-3">
      <label className="flex min-h-11 cursor-pointer items-start gap-3 text-base font-bold">
        <input
          type="checkbox"
          checked={active}
          aria-describedby={`${id}-aide`}
          aria-busy={enCours}
          onChange={(e) => void changer(e.target.checked)}
          className="mt-1 size-5 shrink-0 cursor-pointer accent-marque"
        />
        Recevoir un courriel à chaque nouvelle publication
      </label>
      <p id={`${id}-aide`} className="text-sm leading-6 text-texte-doux">
        {`Un courriel est envoyé à ${compte.courriel} à chaque publication des prévisions, en général une fois par mois${NBSP}: la réunion concernée, le message de confiance de la réunion et les risques de hausse sur vos marchés suivis. Chaque courriel contient un lien pour vous désabonner en un clic. Cette option est désactivée tant que vous ne l'avez pas cochée.`}
      </p>
      {courrielsActifs ? null : (
        <p role="status" className="text-sm leading-6 font-medium">
          Les courriels ne sont pas encore en service{NBSP}: votre choix s&apos;appliquera aux publications qui suivront leur mise en service.
        </p>
      )}
      <MessageErreur>{erreur}</MessageErreur>
      <div role="status" aria-live="polite">
        {confirmation ? <p className="text-sm font-medium">{confirmation}</p> : null}
      </div>
    </div>
  );
}

/** Marchés suivis du compte, chacun avec « Ne plus suivre » (DELETE /favoris/{id}). */
function ListeMarchesSuivis({ favoris }: { favoris: Favori[] | null }) {
  const routeur = useRouter();
  const [liste, setListe] = useState(favoris);
  const [recue, setRecue] = useState(favoris);
  if (favoris !== recue) {
    setRecue(favoris);
    setListe(favoris);
  }
  const [erreur, setErreur] = useState<string>();
  const [annonce, setAnnonce] = useState<string>();
  const [enCours, setEnCours] = useState<number | null>(null);
  // Après un retrait, le focus passe au marché suivant (ou précédent), sinon au titre de la liste.
  // `n` : compteur, pour que deux retraits successifs vers le même voisin redonnent le focus à chaque fois.
  const [cible, setCible] = useState<{ id: number | "titre"; n: number } | null>(null);
  const titre = useRef<HTMLHeadingElement>(null);
  const boutons = useRef(new Map<number, HTMLButtonElement>());

  useEffect(() => {
    if (cible === null) return;
    (cible.id === "titre" ? titre.current : boutons.current.get(cible.id))?.focus();
  }, [cible]);

  async function retirer(f: Favori) {
    if (enCours !== null || liste === null) return;
    setEnCours(f.market_id);
    setErreur(undefined);
    setAnnonce(undefined);
    const message = await changerSuivi(f.market_id, false);
    if (message === null) {
      const rang = liste.findIndex((m) => m.market_id === f.market_id);
      const voisin = liste[rang + 1] ?? liste[rang - 1];
      setListe(liste.filter((m) => m.market_id !== f.market_id));
      setAnnonce(`${f.marche} n'est plus suivi.`);
      setCible((c) => ({ id: voisin ? voisin.market_id : "titre", n: (c?.n ?? 0) + 1 }));
      routeur.refresh();
    } else {
      setErreur(message);
    }
    setEnCours(null);
  }

  return (
    <div className="space-y-3">
      <h3 id="titre-liste-suivis" ref={titre} tabIndex={-1} className="text-lg font-bold focus:outline-none focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-marque">
        Marchés suivis
      </h3>
      <MessageErreur>{erreur}</MessageErreur>
      <div role="status" aria-live="polite">
        {annonce ? <p className="text-sm font-medium">{annonce}</p> : null}
      </div>
      {liste === null ? (
        <p className="text-base leading-7">
          La liste de vos marchés suivis est momentanément indisponible. Rechargez la page pour réessayer.
        </p>
      ) : liste.length === 0 ? (
        <p className="text-base leading-7">
          {`Vous ne suivez aucun marché. Ouvrez la fiche d'un marché (depuis la carte, par exemple) et choisissez «${NBSP}Suivre ce marché${NBSP}»${NBSP}: vous retrouverez ses prévisions sur l'accueil et dans la liste filtrée.`}
        </p>
      ) : (
        <ul aria-labelledby="titre-liste-suivis" className="divide-y divide-bordure rounded-lg border border-bordure">
          {liste.map((f) => (
            <li key={f.market_id} className="flex flex-wrap items-center justify-between gap-x-4 gap-y-2 px-4 py-3">
              <div className="min-w-0">
                <Link href={`/marches/${f.market_id}`} className="font-bold text-marque underline underline-offset-4">
                  {f.marche}
                </Link>
                <p className="text-sm text-texte-doux">{f.region_libelle}</p>
              </div>
              <button
                type="button"
                ref={(el) => {
                  if (el) boutons.current.set(f.market_id, el);
                  else boutons.current.delete(f.market_id);
                }}
                onClick={() => void retirer(f)}
                aria-busy={enCours === f.market_id}
                className="inline-flex h-10 cursor-pointer items-center gap-2 rounded-lg border border-bordure-forte bg-fond px-3 text-sm font-bold text-texte hover:bg-surface focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-marque"
              >
                {enCours === f.market_id ? <LoaderCircle aria-hidden="true" className="size-4 animate-spin" /> : null}
                Ne plus suivre <span className="sr-only">{f.marche}</span>
              </button>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}

function Notifications({ compte, favoris, courrielsActifs }: { compte: Compte; favoris: Favori[] | null; courrielsActifs: boolean }) {
  return (
    <Bloc id="titre-notifications" ancre="notifications" titre="Notifications et marchés suivis">
      <PreferenceNotifications compte={compte} courrielsActifs={courrielsActifs} />
      <ListeMarchesSuivis favoris={favoris} />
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

/**
 * `favoris` : marchés suivis (`GET /favoris`) ; `null` si l'API ne les a pas fournis.
 * `courrielsActifs` : faux tant que les courriels ne sont pas en service (`GET /configuration`).
 */
export function CompteContenu({
  compte,
  favoris,
  courrielsActifs = true,
}: {
  compte: Compte;
  favoris: Favori[] | null;
  courrielsActifs?: boolean;
}) {
  return (
    <div className="space-y-6">
      <FormulaireProfil compte={compte} />
      <ChoixTheme />
      <Notifications compte={compte} favoris={favoris} courrielsActifs={courrielsActifs} />
      <FormulaireMotDePasse />
      <Sessions />
      <Suppression />
    </div>
  );
}
