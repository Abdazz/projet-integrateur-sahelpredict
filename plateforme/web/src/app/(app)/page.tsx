import { siIndisponible } from "@/lib/api/serveur";
import { ApercuCarte } from "@/components/reunion/ApercuCarte";
import { BandeauConfiance } from "@/components/reunion/BandeauConfiance";
import { CarteMarchesSuivis } from "@/components/reunion/CarteMarchesSuivis";
import { ChiffresCles } from "@/components/reunion/ChiffresCles";
import { ListeASurveiller } from "@/components/reunion/ListeASurveiller";
import { MessageEtat } from "@/components/reunion/MessageEtat";
import { MessageDonneesAnciennes } from "@/components/reunion/MessageDonneesAnciennes";
import { chargerFavoris } from "@/lib/favoris-serveur";
import { formatMois } from "@/lib/format";
import { chargerMoi } from "@/lib/moi-serveur";
import { avecReunion } from "@/lib/reunion";
import { chargerReunion } from "@/lib/reunion-serveur";

export const metadata = { title: "Ma réunion du mois" };

const ESPACE = "\u00a0";

type Parametres = { searchParams: Promise<{ reunion?: string | string[] }> };

export default async function Accueil({ searchParams }: Parametres) {
  const resultat = await chargerReunion((await searchParams).reunion);
  if (resultat.statut === "message") {
    return <MessageEtat titre={resultat.titre} texte={resultat.texte} lien={resultat.lien} />;
  }
  const { data, api } = resultat;
  const mois_reunion = formatMois(data.mois_reunion);
  const mois_cible = formatMois(data.mois_cible);
  const ancien = data.etat.etat === "donnees_trop_anciennes";
  const reunionPortee = resultat.demande;
  // En « données trop anciennes », ni carte ni marchés suivis : rien n'est demandé. `chargerMoi` est partagé avec la
  // coquille (un seul GET /moi) ; marchés suivis indisponibles (`null`) : la carte est masquée plutôt que fausse.
  const [reponseMarches, favoris, moi] = ancien
    ? [null, null, null]
    : await Promise.all([api.GET("/api/v1/marches").catch(siIndisponible), chargerFavoris(), chargerMoi()]);
  const marches = reponseMarches?.data ?? [];

  return (
    <div className="space-y-8">
      <header className="space-y-2">
        <h1 className="text-3xl leading-tight font-bold tracking-tight md:text-4xl">
          Réunion de {mois_reunion}
          {ESPACE}: prévisions pour {mois_cible}
        </h1>
        <p className="text-base text-texte-doux">
          {ancien
            ? data.dernier_mois_publie
              ? `Derniers prix publiés${ESPACE}: ${formatMois(data.dernier_mois_publie)}`
              : "Aucun prix publié"
            : data.mois_origine
              ? // Prix connus à la date de la publication de cette réunion (une réunion passée garde les siens).
                `Derniers prix publiés à la date de la publication${ESPACE}: ${formatMois(data.mois_origine)} · horizon de ${data.horizon} mois`
              : "Aucun prix publié"}
        </p>
      </header>

      <BandeauConfiance etat={data.etat} />

      {ancien ? (
        <MessageDonneesAnciennes retour="les prévisions reviendront" />
      ) : (
        <>
          <ChiffresCles chiffres={data.chiffres} lignes={data.lignes} />
          {favoris ? (
            <CarteMarchesSuivis
              lignes={data.lignes}
              suivis={favoris.map((m) => m.market_id)}
              // Compte non lu (`null`) : pas d'invitation au courriel, faute de connaître la préférence.
              notifications={moi?.notifications_publication ?? true}
              hrefListe={avecReunion("/marches?suivis=1", reunionPortee)}
            />
          ) : null}
          <div className="grid gap-8 lg:grid-cols-[minmax(0,7fr)_minmax(0,5fr)]">
            <ListeASurveiller
              lignes={data.lignes}
              alertes={data.chiffres.alertes}
              hrefTout={avecReunion("/marches", reunionPortee)}
              etat={data.etat.etat}
            />
            <ApercuCarte
              href={avecReunion("/carte", reunionPortee)}
              lignes={data.lignes}
              marches={marches}
              etat={data.etat.etat}
              reunion={reunionPortee}
            />
          </div>
        </>
      )}
    </div>
  );
}
