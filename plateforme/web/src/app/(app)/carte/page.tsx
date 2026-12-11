import { siIndisponible } from "@/lib/api/serveur";
import { VueCarte } from "@/components/carte/VueCarte";
import { BandeauConfiance } from "@/components/reunion/BandeauConfiance";
import { MessageEtat } from "@/components/reunion/MessageEtat";
import { formatMois } from "@/lib/format";
import { chargerReunion } from "@/lib/reunion-serveur";

export const metadata = { title: "Carte des marchés" };

type Parametres = { searchParams: Promise<{ reunion?: string | string[] }> };

export default async function PageCarte({ searchParams }: Parametres) {
  const resultat = await chargerReunion((await searchParams).reunion, "/carte");
  if (resultat.statut === "message") {
    return <MessageEtat titre={resultat.titre} texte={resultat.texte} lien={resultat.lien} />;
  }
  const { data, api } = resultat;
  const ancien = data.etat.etat === "donnees_trop_anciennes";
  const marches = ancien ? [] : ((await api.GET("/api/v1/marches").catch(siIndisponible))?.data ?? null);

  return (
    <div className="space-y-6">
      <header className="space-y-1">
        <h1 className="text-3xl leading-tight font-bold tracking-tight md:text-4xl">Carte des marchés</h1>
        <p className="text-base text-texte-doux">
          Variation prévue pour {formatMois(data.mois_cible)}, réunion de {formatMois(data.mois_reunion)}
        </p>
      </header>

      <BandeauConfiance etat={data.etat} />

      {ancien ? (
        <p className="max-w-2xl text-base leading-7">
          Les prix du mois n&apos;ont pas encore été publiés. Attendez la prochaine publication&nbsp;: la carte
          reviendra dès que les derniers prix seront disponibles.
        </p>
      ) : marches === null ? (
        <p role="alert" className="text-base">
          Service momentanément indisponible, réessayez.
        </p>
      ) : (
        <VueCarte lignes={data.lignes} marches={marches} etat={data.etat.etat} reunion={resultat.demande} />
      )}
    </div>
  );
}
