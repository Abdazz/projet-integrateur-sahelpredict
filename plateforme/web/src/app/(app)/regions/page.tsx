import { siIndisponible } from "@/lib/api/serveur";
import { marchesParRegion, SyntheseRegions } from "@/components/regions/SyntheseRegions";
import { BandeauConfiance } from "@/components/reunion/BandeauConfiance";
import { MessageEtat } from "@/components/reunion/MessageEtat";
import { formatMois } from "@/lib/format";
import { chargerReunion } from "@/lib/reunion-serveur";

export const metadata = { title: "Synthèse par région" };

type Parametres = { searchParams: Promise<{ reunion?: string | string[] }> };

export default async function PageRegions({ searchParams }: Parametres) {
  const resultat = await chargerReunion((await searchParams).reunion, "/regions");
  if (resultat.statut === "message") {
    return <MessageEtat titre={resultat.titre} texte={resultat.texte} lien={resultat.lien} />;
  }
  const { data, api } = resultat;
  const ancien = data.etat.etat === "donnees_trop_anciennes";
  const synthese = ancien
    ? null
    : await api
        .GET("/api/v1/regions/synthese", { params: { query: { mois_reunion: data.mois_reunion } } })
        .then((r) => r.data ?? null)
        .catch(siIndisponible);
  const libelles = new Map(data.lignes.map((l) => [l.cereale, l.cereale_libelle]));

  return (
    <div className="space-y-6">
      <header className="space-y-1">
        <h1 className="text-3xl leading-tight font-bold tracking-tight md:text-4xl">Synthèse par région</h1>
        <p className="text-base text-texte-doux">
          Prix prévus pour {formatMois(data.mois_cible)}, réunion de {formatMois(data.mois_reunion)}. La région du Sahel
          n&apos;est pas couverte.
        </p>
      </header>

      <BandeauConfiance etat={data.etat} />

      {ancien ? (
        <p className="max-w-2xl text-base leading-7">
          Les prix du mois n&apos;ont pas encore été publiés. Attendez la prochaine publication&nbsp;: la synthèse
          reviendra dès que les derniers prix seront disponibles.
        </p>
      ) : synthese === null ? (
        <p role="alert" className="max-w-2xl text-base leading-7">
          La synthèse n&apos;a pas pu être chargée. Réessayez dans un instant.
        </p>
      ) : synthese.length === 0 ? (
        <p className="max-w-2xl text-base leading-7">Aucune région à afficher pour cette réunion.</p>
      ) : (
        <>
          <p className="max-w-3xl text-base leading-7">
            La variation moyenne compare le prix prévu au dernier prix publié, marché par marché, puis en moyenne par
            région. Un « risque de hausse » est une alerte : il aide à trier les marchés, il ne les désigne pas à coup sûr.
          </p>
          {data.etat.etat === "reference" ? (
            <p className="max-w-3xl text-base leading-7 font-bold">
              Les valeurs affichées sont celles de la règle de référence, pas celles du modèle.
            </p>
          ) : null}
          <SyntheseRegions donnees={synthese} libelles={libelles} suivis={marchesParRegion(data.lignes)} />
        </>
      )}
    </div>
  );
}
