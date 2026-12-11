import Link from "next/link";
import { notFound } from "next/navigation";
import { FiltresJournal } from "@/components/admin/journal/FiltresJournal";
import { TableauJournal } from "@/components/admin/journal/TableauJournal";
import { Pagination } from "@/components/admin/Pagination";
import { MessageEtat } from "@/components/reunion/MessageEtat";
import { exigerAdministrateur } from "@/lib/admin-serveur";
import { adresseJournal, parametresJournal, type ParametresJournal } from "@/lib/admin/journal";
import { apiServeur, siIndisponible } from "@/lib/api/serveur";
import { formatNombre } from "@/lib/format";

type Parametres = { searchParams: Promise<Record<string, string | string[] | undefined>> };

/** Titre calculé après la garde (voir la vue d'ensemble) : rien n'est révélé à un non-administrateur. */
export async function generateMetadata() {
  await exigerAdministrateur();
  return { title: "Journal d'audit" };
}

function enParametres(brut: Record<string, string | string[] | undefined>): URLSearchParams {
  const q = new URLSearchParams();
  for (const [cle, v] of Object.entries(brut)) {
    const premier = Array.isArray(v) ? v[0] : v;
    if (premier !== undefined) q.set(cle, premier);
  }
  return q;
}

export default async function PageJournal({ searchParams }: Parametres) {
  await exigerAdministrateur();
  let parametres: ParametresJournal = parametresJournal(enParametres(await searchParams));
  const api = await apiServeur();
  const lire = (p: ParametresJournal) =>
    api
      .GET("/api/v1/admin/journal", {
        params: { query: { action: p.action as never, du: p.du, au: p.au, acteur: p.acteur, page: p.page } },
      })
      .catch(siIndisponible);
  let r = await lire(parametres);
  // Rôle retiré entre-temps : même réponse qu'une page inexistante.
  if (r?.response.status === 403 || r?.response.status === 404) notFound();
  // Action inconnue de l'API (adresse modifiée à la main) : le filtre est ignoré, les autres sont conservés.
  let filtreIgnore = false;
  if (r?.response.status === 422 && parametres.action) {
    filtreIgnore = true;
    parametres = { ...parametres, action: undefined };
    r = await lire(parametres);
  }
  if (!r?.data) {
    return (
      <MessageEtat
        titre="Journal indisponible"
        texte="Service momentanément indisponible, réessayez."
        lien={{ href: "/admin/journal", libelle: "Recharger la page" }}
      />
    );
  }
  const { elements, total, par_page, actions } = r.data;
  const pages = Math.max(1, Math.ceil(total / par_page));
  const horsLimite = parametres.page > pages;

  return (
    <div className="space-y-6">
      <header className="space-y-1">
        <h1 className="text-3xl leading-tight font-bold tracking-tight md:text-4xl">Journal d&apos;audit</h1>
        <p className="text-base text-texte-doux">
          Connexions, gestion des comptes et publications, les plus récentes d&apos;abord. Les entrées de plus de 12 mois sont purgées.
        </p>
      </header>
      <FiltresJournal parametres={parametres} actions={actions} />
      {filtreIgnore ? (
        <p role="status" className="max-w-2xl text-base leading-7">
          L&apos;action demandée dans l&apos;adresse n&apos;existe pas : ce filtre a été ignoré.
        </p>
      ) : null}
      <p className="text-base">
        {formatNombre(total, 0)} {total > 1 ? "entrées" : "entrée"}
      </p>
      {horsLimite ? (
        <p role="status" className="max-w-2xl text-base leading-7">
          La page {parametres.page} n&apos;existe pas : il n&apos;y a que {pages} {pages > 1 ? "pages" : "page"}.{" "}
          <Link href={adresseJournal({ ...parametres, page: pages })} className="font-bold text-marque underline underline-offset-4">
            Aller à la dernière page
          </Link>
        </p>
      ) : (
        <>
          <TableauJournal entrees={elements} />
          <Pagination
            nom="Pagination du journal"
            page={parametres.page}
            pages={pages}
            adresse={(p) => adresseJournal({ ...parametres, page: p })}
          />
        </>
      )}
    </div>
  );
}
