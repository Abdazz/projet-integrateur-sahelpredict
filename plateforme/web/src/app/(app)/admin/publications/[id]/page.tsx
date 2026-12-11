import { ArrowLeft } from "lucide-react";
import Link from "next/link";
import { notFound } from "next/navigation";
import type { ReactNode } from "react";
import { BadgeNiveau } from "@/components/admin/BadgeNiveau";
import { ActionsPublication } from "@/components/admin/publications/ActionsPublication";
import { ApercuPrevisions } from "@/components/admin/publications/ApercuPrevisions";
import { RapportQualite } from "@/components/admin/publications/RapportQualite";
import { SuiviEtapes } from "@/components/admin/publications/SuiviEtapes";
import { MessageEtat } from "@/components/reunion/MessageEtat";
import { exigerAdministrateur } from "@/lib/admin-serveur";
import { apiServeur, siIndisponible } from "@/lib/api/serveur";
import { formatDateHeure, formatMois } from "@/lib/format";

const NBSP = " ";

const NIVEAU_STATUT: Record<string, string> = { publiee: "ok", brouillon: "attention", abandonnee: "bloquant" };

type Parametres = { params: Promise<{ id: string }> };

/** Identifiant de l'adresse : entier positif (au-delà de 9 chiffres, l'API répondrait 422). */
function lireId(brut: string): number | null {
  return /^[1-9]\d{0,8}$/.test(brut) ? Number(brut) : null;
}

/** Titre calculé après la garde (voir la vue d'ensemble) : rien n'est révélé à un non-administrateur. */
export async function generateMetadata({ params }: Parametres) {
  await exigerAdministrateur();
  const id = lireId((await params).id);
  return { title: id ? `Publication n°${NBSP}${id}` : "Publication" };
}

function Ligne({ terme, children }: { terme: string; children: ReactNode }) {
  return (
    <div className="min-w-0">
      <dt className="text-sm text-texte-doux">{terme}</dt>
      <dd className="text-base break-words">{children}</dd>
    </div>
  );
}

function Empreinte({ valeur }: { valeur: string | null }) {
  return valeur ? <code className="text-sm break-all">{valeur}</code> : <span className="text-texte-doux">non renseignée</span>;
}

export default async function PagePublication({ params }: Parametres) {
  await exigerAdministrateur();
  const id = lireId((await params).id);
  if (id === null) notFound();
  const api = await apiServeur();
  const r = await api
    .GET("/api/v1/admin/publications/{publication_id}", { params: { path: { publication_id: id } } })
    .catch(siIndisponible);
  // Publication inconnue, ou rôle retiré entre-temps : même réponse qu'une page inexistante.
  if (r?.response.status === 403 || r?.response.status === 404) notFound();
  if (!r?.data) {
    return (
      <MessageEtat
        titre="Publication indisponible"
        texte="Service momentanément indisponible, réessayez."
        lien={{ href: `/admin/publications/${id}`, libelle: "Recharger la page" }}
      />
    );
  }
  const detail = r.data;
  const p = detail.publication;
  const origine = formatMois(p.mois_origine);
  // Libellés des céréales fournis par l'API (lignes de l'aperçu), pour les détails du rapport de qualité.
  const cereales = Object.fromEntries([...detail.apercu_h3, ...detail.apercu_h4].map((l) => [l.cereale, l.cereale_libelle]));

  return (
    <div className="space-y-8">
      <p>
        <Link href="/admin/publications" className="inline-flex min-h-11 items-center gap-2 font-bold text-marque underline underline-offset-4">
          <ArrowLeft aria-hidden="true" className="size-4" />
          Toutes les publications
        </Link>
      </p>

      <header className="space-y-4">
        <div className="space-y-2">
          <h1 className="text-3xl leading-tight font-bold tracking-tight md:text-4xl">
            Publication n°{NBSP}{p.id}
          </h1>
          <div className="flex flex-wrap items-center gap-3 text-base">
            <span>Prévisions d&apos;origine {origine}</span>
            <BadgeNiveau niveau={NIVEAU_STATUT[p.statut] ?? "attention"} libelle={p.statut_libelle} />
          </div>
        </div>
        <dl className="grid gap-x-6 gap-y-3 rounded-lg border border-bordure bg-surface p-5 sm:grid-cols-2 xl:grid-cols-3">
          <Ligne terme="Origine">{origine}</Ligne>
          <Ligne terme="Statut">{p.statut_libelle}</Ligne>
          <Ligne terme="Source et méthode">
            {p.source_libelle}, {p.methode_libelle}
          </Ligne>
          <Ligne terme="Créée le">{formatDateHeure(p.cree_le)}</Ligne>
          <Ligne terme="Auteur">{p.auteur_libelle}</Ligne>
          {p.publiee_le ? (
            <Ligne terme="Publiée le">
              {formatDateHeure(p.publiee_le)}
              {p.publiee_par_libelle ? `, par ${p.publiee_par_libelle}` : ""}
            </Ligne>
          ) : null}
          {p.abandonnee_le ? <Ligne terme="Abandonnée le">{formatDateHeure(p.abandonnee_le)}</Ligne> : null}
          <Ligne terme="Version du modèle">{p.version_modele ?? <span className="text-texte-doux">non renseignée</span>}</Ligne>
          <Ligne terme="Commit">
            <Empreinte valeur={p.commit} />
          </Ligne>
          <Ligne terme="Empreinte du modèle (SHA-256)">
            <Empreinte valeur={p.empreinte_modele} />
          </Ligne>
          <Ligne terme="Empreinte des données (SHA-256)">
            <Empreinte valeur={p.empreinte_donnees} />
          </Ligne>
        </dl>
        {p.statut === "brouillon" ? (
          <p className="max-w-3xl text-base leading-7">
            Relisez les étapes, le rapport de qualité et l&apos;aperçu des prévisions, puis décidez{NBSP}:{" "}
            <a href="#decision" className="font-bold text-marque underline underline-offset-4">
              publier ou abandonner
            </a>
            .
          </p>
        ) : null}
      </header>

      {detail.travail ? (
        <SuiviEtapes travailId={detail.travail.id} initial={detail.travail} fige />
      ) : (
        <section aria-labelledby="titre-etapes" className="space-y-2">
          <h2 id="titre-etapes" className="text-xl font-bold">
            Étapes de la préparation
          </h2>
          <p className="text-base leading-7">Aucune préparation enregistrée pour cette publication ({p.source_libelle}).</p>
        </section>
      )}

      <RapportQualite rapport={detail.rapport} cereales={cereales} />
      <ApercuPrevisions apercuH3={detail.apercu_h3} apercuH4={detail.apercu_h4} statut={p.statut} />
      <ActionsPublication detail={detail} />
    </div>
  );
}
