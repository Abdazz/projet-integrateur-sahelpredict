import Link from "next/link";
import type { ReactNode } from "react";
import { BandeauConfiance } from "@/components/reunion/BandeauConfiance";
import type { components } from "@/lib/api/types";
import { formatDateHeure, formatMois, formatNombre } from "@/lib/format";

type Apercu = components["schemas"]["ApercuSortie"];

const NBSP = "\u00a0";

function Carte({ titre, id, children, lien }: { titre: string; id: string; children: ReactNode; lien?: { href: string; libelle: string } }) {
  return (
    <section aria-labelledby={id} className="flex min-w-0 flex-col gap-3 rounded-lg border border-bordure bg-surface p-5">
      <h2 id={id} className="text-base font-bold">
        {titre}
      </h2>
      <div className="flex-1 space-y-1 text-base leading-7">{children}</div>
      {lien ? (
        <p>
          <Link href={lien.href} className="font-bold text-marque underline underline-offset-4">
            {lien.libelle}
          </Link>
        </p>
      ) : null}
    </section>
  );
}

function Nombre({ valeur, unite }: { valeur: number; unite: [string, string] }) {
  return (
    <p className="flex items-baseline gap-2">
      <span className="text-4xl leading-none font-bold tabular-nums">{formatNombre(valeur, 0)}</span>{" "}
      <span className="text-sm text-texte-doux">{valeur > 1 ? unite[1] : unite[0]}</span>
    </p>
  );
}

function Ligne({ terme, children }: { terme: string; children: ReactNode }) {
  return (
    <div className="flex flex-wrap gap-x-1.5">
      <dt className="text-texte-doux">
        {terme}
        {NBSP}:
      </dt>
      <dd className="min-w-0">{children}</dd>
    </div>
  );
}

/** Carte du travail du mois : brouillon à relire, sinon préparation en cours (ou interrompue), sinon rien en cours. */
function CartePreparation({ brouillon, travail }: { brouillon: Apercu["brouillon"]; travail: Apercu["travail_en_cours"] }) {
  if (brouillon) {
    return (
      <Carte
        id="carte-preparation"
        titre="Brouillon à relire"
        lien={{ href: `/admin/publications/${brouillon.id}`, libelle: "Relire le brouillon" }}
      >
        <dl>
          <Ligne terme="Origine">{formatMois(brouillon.mois_origine)}</Ligne>
          <Ligne terme="Préparé le">{formatDateHeure(brouillon.cree_le)}</Ligne>
          <Ligne terme="Par">{brouillon.auteur_libelle}</Ligne>
        </dl>
      </Carte>
    );
  }
  if (travail) {
    const courante = travail.etapes.find((e) => e.statut === "en_cours");
    return (
      <Carte
        id="carte-preparation"
        titre={travail.interrompu ? "Préparation interrompue" : "Préparation en cours"}
        lien={{ href: "/admin/publications", libelle: "Suivre la préparation" }}
      >
        <dl>
          <Ligne terme="Statut">{travail.statut_libelle}</Ligne>
          {courante ? <Ligne terme="Étape">{courante.libelle}</Ligne> : null}
          <Ligne terme="Lancée le">{formatDateHeure(travail.debut)}</Ligne>
          <Ligne terme="Par">{travail.cree_par_libelle}</Ligne>
        </dl>
      </Carte>
    );
  }
  return (
    <Carte
      id="carte-preparation"
      titre="Préparation de la publication"
      lien={{ href: "/admin/publications", libelle: "Préparer une publication" }}
    >
      <p>Aucun brouillon à relire ni préparation en cours.</p>
    </Carte>
  );
}

type Decompte = NonNullable<Apercu["notifications_derniere_publication"]>;
/** Ordre d'affichage des décomptes ; les libellés viennent de l'API (`libelles`). */
const STATUTS = ["envoyees", "en_attente", "echec", "ignorees"] as const satisfies readonly (keyof Decompte)[];

/**
 * Courriels de la dernière publication : décomptes par statut (libellés de l'API). La commande de relance n'apparaît
 * que s'il reste des courriels relançables (en attente, ou en échec à moins de 3 tentatives) ; des échecs qui ne le
 * sont plus reçoivent une note.
 */
function CarteCourriels({
  decompte,
  actifs,
  message,
}: {
  decompte: Apercu["notifications_derniere_publication"];
  actifs: boolean;
  message: string | null;
}) {
  return (
    <Carte id="carte-courriels" titre="Courriels de la dernière publication">
      {!actifs && message ? <p role="status">{message}</p> : null}
      {decompte ? (
        <>
          <dl>
            {STATUTS.map((statut) => (
              <Ligne key={statut} terme={decompte.libelles[statut] ?? statut}>
                {formatNombre(decompte[statut], 0)}
              </Ligne>
            ))}
          </dl>
          {!actifs ? null : decompte.relancables > 0 ? (
            <p className="text-sm">
              Relance{NBSP}: <code className="break-words">python -m taches.envoyer_notifications</code>{" "}(3 tentatives au plus par courriel)
            </p>
          ) : decompte.echec > 0 ? (
            <p className="text-sm">Échecs définitifs après 3 tentatives (aucune relance possible).</p>
          ) : null}
        </>
      ) : actifs || !message ? (
        <p>Aucun courriel pour la dernière publication.</p>
      ) : null}
    </Carte>
  );
}

/**
 * Vue d'ensemble de l'administration (`GET /admin/apercu`) : demandes d'accès et de suppression, dernière
 * publication, brouillon ou préparation en cours, bandeau de la réunion du mois (tel que le voient les analystes).
 */
export function VueEnsemble({ apercu }: { apercu: Apercu }) {
  const derniere = apercu.derniere_publication;
  const reunion = formatMois(apercu.mois_reunion);

  return (
    <div className="space-y-8">
      <header className="space-y-2">
        <h1 className="text-3xl leading-tight font-bold tracking-tight md:text-4xl">Administration</h1>
        <p className="text-base text-texte-doux">Vue d&apos;ensemble pour la réunion de {reunion}.</p>
      </header>

      <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-3">
        <Carte
          id="carte-demandes"
          titre="Demandes d'accès en attente"
          lien={{ href: "/admin/comptes?statut=en_attente", libelle: "Examiner les demandes" }}
        >
          <Nombre valeur={apercu.demandes_en_attente} unite={["demande", "demandes"]} />
        </Carte>

        <Carte
          id="carte-suppressions"
          titre="Demandes de suppression"
          lien={{ href: "/admin/comptes?suppression_demandee=true", libelle: "Voir les demandes" }}
        >
          <Nombre valeur={apercu.suppressions_demandees} unite={["compte", "comptes"]} />
        </Carte>

        <Carte
          id="carte-publication"
          titre="Dernière publication"
          lien={derniere ? { href: `/admin/publications/${derniere.id}`, libelle: "Voir la publication" } : undefined}
        >
          {derniere ? (
            <dl>
              <Ligne terme="Origine">{formatMois(derniere.mois_origine)}</Ligne>
              <Ligne terme="Publiée le">{derniere.publiee_le ? formatDateHeure(derniere.publiee_le) : "date inconnue"}</Ligne>
              <Ligne terme="Par">{derniere.publiee_par_libelle ?? derniere.auteur_libelle}</Ligne>
            </dl>
          ) : (
            <p>Aucune prévision publiée.</p>
          )}
        </Carte>

        <CartePreparation brouillon={apercu.brouillon} travail={apercu.travail_en_cours} />

        <CarteCourriels
          decompte={apercu.notifications_derniere_publication}
          actifs={apercu.courriels_actifs}
          message={apercu.message_courriels}
        />
      </div>

      <section aria-labelledby="titre-bandeau" className="space-y-3">
        <h2 id="titre-bandeau" className="text-xl font-bold">
          Bandeau de la réunion de {reunion}
        </h2>
        <p className="text-base text-texte-doux">Message de fiabilité affiché aux analystes en tête des pages de la réunion.</p>
        {apercu.bandeau ? (
          <BandeauConfiance etat={apercu.bandeau} />
        ) : (
          <p className="text-base leading-7">
            Aucune publication ne couvre la réunion de {reunion}{NBSP}: aucun bandeau n&apos;est affiché pour l&apos;instant.
          </p>
        )}
      </section>
    </div>
  );
}
