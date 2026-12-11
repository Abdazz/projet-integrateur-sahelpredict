import Link from "next/link";
import { notFound } from "next/navigation";
import { CreationCompte } from "@/components/admin/comptes/CreationCompte";
import { FiltresComptes } from "@/components/admin/comptes/FiltresComptes";
import { PaginationComptes } from "@/components/admin/comptes/PaginationComptes";
import { TableauComptes } from "@/components/admin/comptes/TableauComptes";
import { MessageEtat } from "@/components/reunion/MessageEtat";
import { exigerAdministrateur } from "@/lib/admin-serveur";
import { adresseComptes, lireParametres } from "@/lib/admin/comptes";
import { apiServeur, siIndisponible } from "@/lib/api/serveur";
import { formatNombre } from "@/lib/format";

type Parametres = { searchParams: Promise<Record<string, string | string[] | undefined>> };

/** Titre calculé après la garde (voir la vue d'ensemble) : rien n'est révélé à un non-administrateur. */
export async function generateMetadata() {
  await exigerAdministrateur();
  return { title: "Comptes" };
}

export default async function PageComptes({ searchParams }: Parametres) {
  const moi = await exigerAdministrateur();
  const parametres = lireParametres(await searchParams);
  const api = await apiServeur();
  const r = await api
    .GET("/api/v1/admin/comptes", {
      params: {
        query: {
          statut: parametres.statut,
          recherche: parametres.recherche || undefined,
          suppression_demandee: parametres.suppression ? true : undefined,
          page: parametres.page,
        },
      },
    })
    .catch(siIndisponible);
  // Rôle retiré entre-temps : même réponse qu'une page inexistante.
  if (r?.response.status === 403 || r?.response.status === 404) notFound();
  if (!r?.data) {
    return (
      <MessageEtat
        titre="Comptes indisponibles"
        texte="Service momentanément indisponible, réessayez."
        lien={{ href: "/admin/comptes", libelle: "Recharger la page" }}
      />
    );
  }
  const { elements, total, par_page, compteurs } = r.data;
  const pages = Math.max(1, Math.ceil(total / par_page));
  const horsLimite = parametres.page > pages;

  return (
    <div className="space-y-6">
      <header className="flex flex-wrap items-end justify-between gap-4">
        <div className="space-y-1">
          <h1 className="text-3xl leading-tight font-bold tracking-tight md:text-4xl">Comptes</h1>
          <p className="text-base text-texte-doux">
            Créer des comptes, valider ou refuser les demandes d&apos;accès, remettre un lien d&apos;accès, gérer les rôles et
            les suppressions.
          </p>
        </div>
        <CreationCompte />
      </header>
      <FiltresComptes parametres={parametres} compteurs={compteurs} />
      <p className="text-base">
        {formatNombre(total, 0)} {total > 1 ? "comptes" : "compte"}
      </p>
      {horsLimite ? (
        <p role="status" className="max-w-2xl text-base leading-7">
          La page {parametres.page} n&apos;existe pas : il n&apos;y a que {pages} {pages > 1 ? "pages" : "page"}.{" "}
          <Link href={adresseComptes({ ...parametres, page: pages })} className="font-bold text-marque underline underline-offset-4">
            Aller à la dernière page
          </Link>
        </p>
      ) : (
        <>
          <TableauComptes comptes={elements} moiCourriel={moi.courriel} />
          <PaginationComptes parametres={parametres} total={total} parPage={par_page} />
        </>
      )}
    </div>
  );
}
