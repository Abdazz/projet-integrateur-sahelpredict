import { Suspense } from "react";
import { TableauPrevisions } from "@/components/liste/TableauPrevisions";
import { BandeauConfiance } from "@/components/reunion/BandeauConfiance";
import { MessageEtat } from "@/components/reunion/MessageEtat";
import { MessageDonneesAnciennes } from "@/components/reunion/MessageDonneesAnciennes";
import { chargerFavoris } from "@/lib/favoris-serveur";
import { formatMois } from "@/lib/format";
import { chargerReunion } from "@/lib/reunion-serveur";

export const metadata = { title: "Liste des prévisions" };

type Parametres = { searchParams: Promise<{ reunion?: string | string[] }> };

export default async function PageMarches({ searchParams }: Parametres) {
  // Marchés suivis (étoile et filtre `suivis=1`) demandés en même temps que la réunion ; `null` si l'API ne répond pas.
  const [resultat, favorisCharges] = await Promise.all([
    chargerReunion((await searchParams).reunion, "/marches"),
    chargerFavoris(),
  ]);
  if (resultat.statut === "message") {
    return <MessageEtat titre={resultat.titre} texte={resultat.texte} lien={resultat.lien} />;
  }
  const { data } = resultat;
  const ancien = data.etat.etat === "donnees_trop_anciennes";
  const favoris = ancien ? null : favorisCharges;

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
        <MessageDonneesAnciennes retour="la liste reviendra" />
      ) : (
        <Suspense fallback={<p className="text-base text-texte-doux">Chargement de la liste…</p>}>
          <TableauPrevisions
            key={data.mois_reunion}
            lignes={data.lignes}
            etat={data.etat.etat}
            moisReunion={data.mois_reunion}
            reunion={resultat.demande}
            suivis={favoris ? favoris.map((m) => m.market_id) : null}
          />
        </Suspense>
      )}
    </div>
  );
}
