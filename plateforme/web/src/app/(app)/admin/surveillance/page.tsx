import Link from "next/link";
import { notFound } from "next/navigation";
import { IndicateurSurveillance } from "@/components/admin/IndicateurSurveillance";
import { RapportQualite } from "@/components/admin/publications/RapportQualite";
import { BandeauConfiance } from "@/components/reunion/BandeauConfiance";
import { MessageEtat } from "@/components/reunion/MessageEtat";
import { exigerAdministrateur } from "@/lib/admin-serveur";
import { apiServeur, siIndisponible } from "@/lib/api/serveur";

/** Titre calculé après la garde (voir la vue d'ensemble) : rien n'est révélé à un non-administrateur. */
export async function generateMetadata() {
  await exigerAdministrateur();
  return { title: "Surveillance" };
}

export default async function PageSurveillance() {
  await exigerAdministrateur();
  const api = await apiServeur();
  const r = await api.GET("/api/v1/admin/surveillance").catch(siIndisponible);
  // Rôle retiré entre-temps : même réponse qu'une page inexistante.
  if (r?.response.status === 403 || r?.response.status === 404) notFound();
  if (!r?.data) {
    return (
      <MessageEtat
        titre="Surveillance indisponible"
        texte="Service momentanément indisponible, réessayez."
        lien={{ href: "/admin/surveillance", libelle: "Recharger la page" }}
      />
    );
  }
  const { indicateurs, bandeau, rapport, rapport_publication_id: publicationId, cereales } = r.data;

  return (
    <div className="space-y-8">
      <header className="space-y-1">
        <h1 className="text-3xl leading-tight font-bold tracking-tight md:text-4xl">Surveillance du modèle</h1>
        <p className="max-w-3xl text-base leading-7 text-texte-doux">
          Les indicateurs portent sur les prévisions à 3 mois ; un mois cible sans publication archivée avant ses prix n&apos;est pas compté.
        </p>
      </header>

      <section aria-labelledby="titre-indicateurs" className="space-y-4">
        <h2 id="titre-indicateurs" className="text-xl font-bold">
          Cinq indicateurs
        </h2>
        <ul className="grid gap-4 md:grid-cols-2 xl:grid-cols-3">
          {indicateurs.map((i) => (
            <li key={i.code} className="min-w-0">
              <IndicateurSurveillance indicateur={i} />
            </li>
          ))}
        </ul>
      </section>

      <section aria-labelledby="titre-bandeau" className="space-y-4">
        <h2 id="titre-bandeau" className="text-xl font-bold">
          Bandeau affiché aux analystes
        </h2>
        {bandeau ? (
          <BandeauConfiance etat={bandeau} />
        ) : (
          <p className="max-w-2xl text-base leading-7">Aucune réunion publiée : aucun bandeau n&apos;est affiché pour l&apos;instant.</p>
        )}
      </section>

      <div className="space-y-4">
        {rapport ? (
          <>
            <RapportQualite rapport={rapport} cereales={cereales} />
            {publicationId ? (
              <p>
                <Link href={`/admin/publications/${publicationId}`} className="font-bold text-marque underline underline-offset-4">
                  Voir la publication n°&nbsp;{publicationId}
                </Link>
              </p>
            ) : null}
          </>
        ) : (
          <section aria-labelledby="titre-rapport" className="space-y-2">
            <h2 id="titre-rapport" className="text-xl font-bold">
              Dernier rapport de qualité
            </h2>
            <p className="max-w-2xl text-base leading-7">
              Aucune publication n&apos;a encore de rapport de qualité : le premier sera produit par la prochaine préparation.
            </p>
          </section>
        )}
      </div>
    </div>
  );
}
