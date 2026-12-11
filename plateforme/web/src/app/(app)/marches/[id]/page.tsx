import { siIndisponible } from "@/lib/api/serveur";
import { ChevronRight } from "lucide-react";
import Link from "next/link";
import { notFound } from "next/navigation";
import { BoutonSuivre } from "@/components/fiche/BoutonSuivre";
import { ContenuFiche, type DonneesCereale } from "@/components/fiche/ContenuFiche";
import { QualiteDonnees } from "@/components/fiche/QualiteDonnees";
import { Voisins } from "@/components/fiche/Voisins";
import { BandeauConfiance } from "@/components/reunion/BandeauConfiance";
import { MessageEtat } from "@/components/reunion/MessageEtat";
import { formatMois } from "@/lib/format";
import { avecReunion } from "@/lib/reunion";
import { chargerFavoris } from "@/lib/favoris-serveur";
import { chargerFiche } from "@/lib/fiche-serveur";
import { chargerReunionPartagee } from "@/lib/reunion-serveur";

const CEREALES = ["mil", "sorgho", "mais"] as const;

type Parametres = {
  params: Promise<{ id: string }>;
  searchParams: Promise<{ reunion?: string | string[] }>;
};

const ID_MARCHE = /^[1-9]\d{0,9}$/;
const demandeDe = (brut: string | string[] | undefined) => (Array.isArray(brut) ? brut[0] : brut);

export async function generateMetadata({ params, searchParams }: Parametres) {
  const { id } = await params;
  if (!ID_MARCHE.test(id)) return { title: "Marché introuvable" };
  const r = await chargerReunionPartagee(demandeDe((await searchParams).reunion), "/");
  if (r.statut !== "ok") return { title: "Fiche d'un marché" };
  const f = await chargerFiche(Number(id), r.data.mois_reunion);
  if (f.statut === "ok") return { title: f.fiche.nom };
  return { title: f.statut === "marche_inconnu" ? "Marché introuvable" : "Fiche d'un marché" };
}

export default async function FicheMarche({ params, searchParams }: Parametres) {
  const { id } = await params;
  // Seuls des entiers positifs sont des identifiants de marché : le reste n'appelle même pas l'API.
  if (!ID_MARCHE.test(id)) notFound();
  const marketId = Number(id);

  const resultat = await chargerReunionPartagee(demandeDe((await searchParams).reunion), "/");
  if (resultat.statut === "message") {
    return <MessageEtat titre={resultat.titre} texte={resultat.texte} lien={resultat.lien} />;
  }
  const { data, api, demande } = resultat;
  const retourListe = { href: avecReunion("/marches", demande), libelle: "Revenir à la liste des prévisions" };

  const reponse = await chargerFiche(marketId, data.mois_reunion);
  if (reponse.statut === "marche_inconnu") notFound();
  if (reponse.statut === "reunion_inconnue") {
    return (
      <MessageEtat
        titre="Réunion introuvable"
        texte={`Aucune prévision n'a été publiée pour la réunion de ${formatMois(data.mois_reunion)}. Choisissez une autre réunion dans la liste de l'en-tête.`}
        lien={retourListe}
      />
    );
  }
  if (reponse.statut === "indisponible") {
    return <MessageEtat titre="Service momentanément indisponible" texte="Service momentanément indisponible, réessayez." lien={retourListe} />;
  }
  const f = reponse.fiche;

  // Séries et prévisions passées des trois céréales : le basculement du graphique est alors immédiat.
  const series: Promise<DonneesCereale[]> = Promise.all(
    CEREALES.map(async (code) => {
      const [serie, passees] = await Promise.all([
        api.GET("/api/v1/marches/{market_id}/series", { params: { path: { market_id: marketId }, query: { cereale: code } } }).catch(siIndisponible),
        api
          .GET("/api/v1/marches/{market_id}/previsions-passees", { params: { path: { market_id: marketId }, query: { cereale: code } } })
          .catch(siIndisponible),
      ]);
      const ligne = f.lignes.find((l) => l.cereale === code);
      // Un appel en échec donne `null` (« Données indisponibles »), jamais une liste vide qui dirait « rien ».
      return { code, libelle: ligne?.cereale_libelle ?? f.libelles_cereales[code] ?? code, points: serie?.data ?? null, passees: passees?.data ?? null };
    }),
  );
  // Marchés suivis : `null` si l'API ne répond pas, le bouton est alors masqué plutôt que faux.
  const [parCereale, favoris] = await Promise.all([series, chargerFavoris()]);

  const libelles = f.libelles_cereales;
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

      <header className="flex flex-wrap items-start justify-between gap-x-6 gap-y-4">
        <div className="min-w-0 space-y-1">
          <h1 className="text-3xl leading-tight font-bold tracking-tight md:text-4xl">{f.nom}</h1>
          <p className="text-base text-texte-doux">
            {f.region_libelle}, réunion de {formatMois(data.mois_reunion)}, prix prévus pour {formatMois(data.mois_cible)}
          </p>
        </div>
        {favoris ? <BoutonSuivre marketId={f.market_id} suivi={favoris.some((m) => m.market_id === f.market_id)} /> : null}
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
            ? "Les derniers prix publiés datent de trop longtemps pour cette réunion. Attendez la prochaine publication : la prévision reviendra dès que les derniers prix seront disponibles."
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
