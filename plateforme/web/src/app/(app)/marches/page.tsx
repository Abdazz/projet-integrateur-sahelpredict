import { Suspense } from "react";
import { TableauPrevisions } from "@/components/liste/TableauPrevisions";
import { BandeauConfiance } from "@/components/reunion/BandeauConfiance";
import { MessageEtat } from "@/components/reunion/MessageEtat";
import { formatMois } from "@/lib/format";
import { chargerReunion } from "@/lib/reunion-serveur";

export const metadata = { title: "Liste des prévisions" };

type Parametres = { searchParams: Promise<{ reunion?: string | string[] }> };

export default async function PageMarches({ searchParams }: Parametres) {
  const resultat = await chargerReunion((await searchParams).reunion, "/marches");
  if (resultat.statut === "message") {
    return <MessageEtat titre={resultat.titre} texte={resultat.texte} lien={resultat.lien} />;
  }
  const { data } = resultat;
  const ancien = data.etat.etat === "donnees_trop_anciennes";

  return (
    <div className="space-y-6">
      <header className="space-y-1">
        <h1 className="text-3xl leading-tight font-bold tracking-tight md:text-4xl">Liste des prévisions</h1>
        <p className="text-base text-texte-doux">
          Prix prévus pour {formatMois(data.mois_cible)}, réunion de {formatMois(data.mois_reunion)}
        </p>
      </header>

      <BandeauConfiance etat={data.etat} />

      {ancien ? (
        <p className="max-w-2xl text-base leading-7">
          Les prix du mois n&apos;ont pas encore été publiés. Attendez la prochaine publication&nbsp;: la liste
          reviendra dès que les derniers prix seront disponibles.
        </p>
      ) : (
        <Suspense fallback={<p className="text-base text-texte-doux">Chargement de la liste…</p>}>
          <TableauPrevisions
            key={data.mois_reunion}
            lignes={data.lignes}
            etat={data.etat.etat}
            moisReunion={data.mois_reunion}
            reunion={resultat.demande}
          />
        </Suspense>
      )}
    </div>
  );
}
