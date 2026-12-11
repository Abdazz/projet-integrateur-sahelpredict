import Link from "next/link";
import { notFound } from "next/navigation";
import type { ReactNode } from "react";
import { BadgeNiveau } from "@/components/admin/BadgeNiveau";
import { PreparationPublication } from "@/components/admin/publications/FormulairePreparation";
import { MessageEtat } from "@/components/reunion/MessageEtat";
import { exigerAdministrateur } from "@/lib/admin-serveur";
import type { PublicationAdmin } from "@/lib/admin/etapes";
import { apiServeur, siIndisponible } from "@/lib/api/serveur";
import { formatDateHeure, formatMois } from "@/lib/format";

const NBSP = " ";

/** Pastille du statut d'une publication : couleurs de l'échelle des données, icône et libellé de l'API. */
const NIVEAU_STATUT: Record<string, string> = { publiee: "ok", brouillon: "attention", abandonnee: "bloquant" };

/** Titre calculé après la garde (voir la vue d'ensemble) : rien n'est révélé à un non-administrateur. */
export async function generateMetadata() {
  await exigerAdministrateur();
  return { title: "Publications" };
}

function Cellule({ etiquette, children }: { etiquette: string; children: ReactNode }) {
  return (
    <td className="block px-4 py-1.5 lg:table-cell lg:px-3 lg:py-3 lg:align-top">
      <span className="block text-sm font-bold text-texte-doux lg:hidden">{etiquette}</span>
      {children}
    </td>
  );
}

function Absent({ children }: { children: ReactNode }) {
  return <span className="text-texte-doux">{children}</span>;
}

function TableauPublications({ publications }: { publications: PublicationAdmin[] }) {
  if (publications.length === 0) {
    return <p className="text-base leading-7">Aucune publication pour l&apos;instant.</p>;
  }
  return (
    <table className="block w-full border-collapse text-left lg:table">
      <caption className="sr-only">Publications, de la plus récente à la plus ancienne</caption>
      <thead className="sr-only lg:not-sr-only lg:table-header-group">
        <tr className="border-b border-bordure-forte text-sm">
          <th scope="col" className="px-3 py-2 font-bold">N°</th>
          <th scope="col" className="px-3 py-2 font-bold">Origine</th>
          <th scope="col" className="px-3 py-2 font-bold">Statut</th>
          <th scope="col" className="px-3 py-2 font-bold">Créée le</th>
          <th scope="col" className="px-3 py-2 font-bold">Publiée le</th>
          <th scope="col" className="px-3 py-2 font-bold">Auteur</th>
          <th scope="col" className="px-3 py-2 font-bold">Version du modèle</th>
          <th scope="col" className="px-3 py-2 font-bold">Commit</th>
        </tr>
      </thead>
      <tbody className="block lg:table-row-group">
        {publications.map((p) => (
          <tr
            key={p.id}
            className="mb-4 block rounded-lg border border-bordure bg-surface py-2 lg:mb-0 lg:table-row lg:rounded-none lg:border-0 lg:border-b lg:bg-transparent lg:py-0"
          >
            <th scope="row" className="block px-4 py-1.5 text-left font-normal lg:table-cell lg:px-3 lg:py-3 lg:align-top">
              <span className="block text-sm font-bold text-texte-doux lg:hidden">N°</span>
              <Link
                href={`/admin/publications/${p.id}`}
                className="inline-flex min-h-6 items-center font-bold whitespace-nowrap text-marque underline underline-offset-4"
              >
                n°{NBSP}{p.id}
                <span className="sr-only">, origine {formatMois(p.mois_origine)}</span>
              </Link>
            </th>
            <Cellule etiquette="Origine">{formatMois(p.mois_origine)}</Cellule>
            <Cellule etiquette="Statut">
              <BadgeNiveau niveau={NIVEAU_STATUT[p.statut] ?? "attention"} libelle={p.statut_libelle} />
            </Cellule>
            <Cellule etiquette="Créée le">
              <span className="text-sm">{formatDateHeure(p.cree_le)}</span>
            </Cellule>
            <Cellule etiquette="Publiée le">
              <span className="text-sm">
                {p.publiee_le ? (
                  formatDateHeure(p.publiee_le)
                ) : p.abandonnee_le ? (
                  <Absent>abandonnée le {formatDateHeure(p.abandonnee_le)}</Absent>
                ) : (
                  <Absent>non publiée</Absent>
                )}
              </span>
            </Cellule>
            <Cellule etiquette="Auteur">
              <span className="block text-sm break-words">{p.auteur_libelle}</span>
              {p.publiee_par_libelle && p.publiee_par_libelle !== p.auteur_libelle ? (
                <span className="block text-sm break-words text-texte-doux">
                  Publiée par {p.publiee_par_libelle}
                </span>
              ) : null}
            </Cellule>
            <Cellule etiquette="Version du modèle">
              <span className="text-sm">{p.version_modele ?? <Absent>non renseignée</Absent>}</span>
            </Cellule>
            <Cellule etiquette="Commit">
              {p.commit ? <code className="text-sm">{p.commit.slice(0, 7)}</code> : <Absent>non renseigné</Absent>}
            </Cellule>
          </tr>
        ))}
      </tbody>
    </table>
  );
}

export default async function PagePublications() {
  await exigerAdministrateur();
  const api = await apiServeur();
  const [liste, apercu] = await Promise.all([
    api.GET("/api/v1/admin/publications").catch(siIndisponible),
    api.GET("/api/v1/admin/apercu").catch(siIndisponible),
  ]);
  // Rôle retiré entre-temps : même réponse qu'une page inexistante.
  for (const r of [liste, apercu]) if (r?.response.status === 403 || r?.response.status === 404) notFound();
  if (!liste?.data || !apercu?.data) {
    return (
      <MessageEtat
        titre="Publications indisponibles"
        texte="Service momentanément indisponible, réessayez."
        lien={{ href: "/admin/publications", libelle: "Recharger la page" }}
      />
    );
  }
  const { brouillon, travail_en_cours: travail } = apercu.data;
  // Le serveur reste juge (409 au lancement) ; ces raisons ne servent qu'à désactiver le bouton.
  const raison = brouillon
    ? `Un brouillon attend sa relecture${NBSP}: publiez-le ou abandonnez-le avant d'en préparer un autre.`
    : travail && travail.statut === "en_cours" && !travail.interrompu
      ? `Une préparation est en cours${NBSP}: attendez sa fin.`
      : null;

  return (
    <div className="space-y-8">
      <header className="space-y-1">
        <h1 className="text-3xl leading-tight font-bold tracking-tight md:text-4xl">Publications</h1>
        <p className="max-w-3xl text-base text-texte-doux">
          Préparer la publication du mois, relire ses contrôles et ses prévisions, puis la publier pour la rendre visible
          des analystes.
        </p>
      </header>
      <PreparationPublication raisonIndisponible={raison} brouillonId={brouillon?.id ?? null} travailEnCours={travail} />
      <section aria-labelledby="titre-liste" className="space-y-3">
        <h2 id="titre-liste" className="text-xl font-bold">
          Toutes les publications
        </h2>
        <TableauPublications publications={liste.data} />
      </section>
    </div>
  );
}
