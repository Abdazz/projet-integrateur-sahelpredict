import { ChevronRight } from "lucide-react";
import Link from "next/link";
import { notFound } from "next/navigation";
import { ContenuFiche, type DonneesCereale } from "@/components/fiche/ContenuFiche";
import { QualiteDonnees } from "@/components/fiche/QualiteDonnees";
import { Voisins } from "@/components/fiche/Voisins";
import { BandeauConfiance } from "@/components/reunion/BandeauConfiance";
import { MessageEtat } from "@/components/reunion/MessageEtat";
import { formatMois } from "@/lib/format";
import { avecReunion } from "@/lib/reunion";
import { chargerReunion } from "@/lib/reunion-serveur";

const CEREALES = ["mil", "sorgho", "mais"] as const;

type Parametres = {
  params: Promise<{ id: string }>;
  searchParams: Promise<{ reunion?: string | string[] }>;
};

export const metadata = { title: "Fiche d'un marché" };

export default async function FicheMarche({ params, searchParams }: Parametres) {
  const { id } = await params;
  // Seuls des entiers positifs sont des identifiants de marché : le reste n'appelle même pas l'API.
  if (!/^[1-9]\d{0,9}$/.test(id)) notFound();
  const marketId = Number(id);

  const resultat = await chargerReunion((await searchParams).reunion, "/");
  if (resultat.statut === "message") {
    return <MessageEtat titre={resultat.titre} texte={resultat.texte} lien={resultat.lien} />;
  }
  const { data, api, demande } = resultat;

  const fiche = await api
    .GET("/api/v1/marches/{market_id}", { params: { path: { market_id: marketId }, query: { mois_reunion: data.mois_reunion } } })
    .catch(() => null);
  if (!fiche) {
    return (
      <MessageEtat
        titre="Service momentanément indisponible"
        texte="Service momentanément indisponible, réessayez."
        lien={{ href: avecReunion("/marches", demande), libelle: "Revenir à la liste des prévisions" }}
      />
    );
  }
  if (fiche.response.status === 404) notFound();
  if (!fiche.data) {
    return (
      <MessageEtat
        titre="Service momentanément indisponible"
        texte="Service momentanément indisponible, réessayez."
        lien={{ href: avecReunion("/marches", demande), libelle: "Revenir à la liste des prévisions" }}
      />
    );
  }
  const f = fiche.data;

  // Séries et prévisions passées des trois céréales : le basculement du graphique est alors immédiat.
  const parCereale: DonneesCereale[] = await Promise.all(
    CEREALES.map(async (code) => {
      const [serie, passees] = await Promise.all([
        api.GET("/api/v1/marches/{market_id}/series", { params: { path: { market_id: marketId }, query: { cereale: code } } }).catch(() => null),
        api
          .GET("/api/v1/marches/{market_id}/previsions-passees", { params: { path: { market_id: marketId }, query: { cereale: code } } })
          .catch(() => null),
      ]);
      const ligne = f.lignes.find((l) => l.cereale === code);
      return { code, libelle: ligne?.cereale_libelle ?? code, points: serie?.data ?? [], passees: passees?.data ?? [] };
    }),
  );

  const libelles = Object.fromEntries(parCereale.map((c) => [c.code, c.libelle]));
  const ancien = data.etat.etat === "donnees_trop_anciennes";

  return (
    <div className="space-y-8">
      <nav aria-label="Fil d'Ariane">
        <ol className="flex flex-wrap items-center gap-1 text-sm text-texte-doux">
          <li>
            <Link href={avecReunion("/marches", demande)} className="font-bold text-marque underline underline-offset-4">
              Liste des prévisions
            </Link>
          </li>
          <li aria-hidden="true">
            <ChevronRight className="size-4" />
          </li>
          <li aria-current="page">{f.nom}</li>
        </ol>
      </nav>

      <header className="space-y-1">
        <h1 className="text-3xl leading-tight font-bold tracking-tight md:text-4xl">{f.nom}</h1>
        <p className="text-base text-texte-doux">
          {f.region_libelle}, réunion de {formatMois(data.mois_reunion)}, prix prévus pour {formatMois(data.mois_cible)}
        </p>
      </header>

      <BandeauConfiance etat={data.etat} />

      <ContenuFiche
        key={data.mois_reunion}
        marche={f.nom}
        lignes={f.lignes}
        apercus={f.apercu_mois_suivant}
        cereales={parCereale}
        moisReunion={data.mois_reunion}
        reference={data.etat.etat === "reference"}
        message={
          ancien
            ? "Les prix du mois n'ont pas encore été publiés. Attendez la prochaine publication : la prévision reviendra dès que les derniers prix seront disponibles."
            : "Aucune prévision n'est publiée pour ce marché ce mois-ci."
        }
      />

      <div className="space-y-10">
        <Voisins voisins={f.voisins} reunion={demande} />
        <QualiteDonnees qualite={f.qualite} libelles={libelles} />
      </div>
    </div>
  );
}
