import Link from "next/link";
import { BandeauConfiance } from "@/components/reunion/BandeauConfiance";
import { ApercuCarte } from "@/components/reunion/ApercuCarte";
import { ChiffresCles } from "@/components/reunion/ChiffresCles";
import { ListeASurveiller } from "@/components/reunion/ListeASurveiller";
import { apiServeur } from "@/lib/api/serveur";
import { formatMois } from "@/lib/format";
import { avecReunion, moisParDefaut, reunionValide } from "@/lib/reunion";

export const metadata = { title: "Ma réunion du mois" };

const ESPACE = " ";

type Parametres = { searchParams: Promise<{ reunion?: string | string[] }> };

function Message({
  titre,
  texte,
  lien,
}: {
  titre: string;
  texte: string;
  lien?: { href: string; libelle: string };
}) {
  return (
    <div role="alert" className="max-w-2xl space-y-3 rounded-lg border border-bordure border-l-[6px] border-l-donnee-alerte bg-surface p-5">
      <h1 className="text-2xl font-bold">{titre}</h1>
      <p className="text-base leading-7">{texte}</p>
      {lien ? (
        <p>
          <Link href={lien.href} className="font-bold text-marque underline underline-offset-4">
            {lien.libelle}
          </Link>
        </p>
      ) : null}
    </div>
  );
}

export default async function Accueil({ searchParams }: Parametres) {
  const brut = (await searchParams).reunion;
  const demande = Array.isArray(brut) ? brut[0] : brut;
  const api = await apiServeur();

  const liste = await api
    .GET("/api/v1/reunions")
    .then((r) => r.data)
    .catch(() => undefined);
  if (!liste) {
    return (
      <Message
        titre="Service momentanément indisponible"
        texte="Service momentanément indisponible, réessayez."
      />
    );
  }
  const mois = liste.map((r) => r.mois_reunion);
  const parDefaut = moisParDefaut(mois, new Date());

  if (parDefaut === null) {
    return (
      <Message
        titre="Aucune réunion publiée"
        texte="Aucune prévision n'a encore été publiée. Revenez après la prochaine publication des prix."
      />
    );
  }

  const retour = {
    href: "/",
    libelle: `Revenir à la réunion de ${formatMois(parDefaut)}`,
  };

  if (demande !== undefined && !reunionValide(demande)) {
    return (
      <Message
        titre="Réunion introuvable"
        texte="Le mois demandé n'est pas valide : indiquez-le sous la forme AAAA-MM, ou choisissez une réunion dans la liste de l'en-tête."
        lien={retour}
      />
    );
  }

  const reunion = demande ?? parDefaut;
  const resultat = await api
    .GET("/api/v1/reunions/{mois_reunion}", { params: { path: { mois_reunion: reunion } } })
    .catch(() => null);
  const data = resultat?.data;

  if (!data) {
    const absente = resultat?.response.status === 404;
    return (
      <Message
        titre="Réunion introuvable"
        texte={
          absente
            ? `Aucune prévision n'a été publiée pour la réunion de ${formatMois(reunion)}. Choisissez une autre réunion dans la liste de l'en-tête.`
            : "Service momentanément indisponible, réessayez."
        }
        lien={retour}
      />
    );
  }

  const mois_reunion = formatMois(data.mois_reunion);
  const mois_cible = formatMois(data.mois_cible);
  const ancien = data.etat.etat === "donnees_trop_anciennes";
  const reunionPortee = demande ?? null;

  return (
    <div className="space-y-8">
      <header className="space-y-2">
        <h1 className="text-3xl leading-tight font-bold tracking-tight md:text-4xl">
          Réunion de {mois_reunion}
          {ESPACE}: prévisions pour {mois_cible}
        </h1>
        <p className="text-base text-texte-doux">
          {data.dernier_mois_publie
            ? `Dernier mois publié${ESPACE}: ${formatMois(data.dernier_mois_publie)} · horizon de ${data.horizon} mois`
            : "Aucun prix publié"}
        </p>
      </header>

      <BandeauConfiance etat={data.etat} />

      {ancien ? (
        <p className="max-w-2xl text-base leading-7">
          Les prix du mois n&apos;ont pas encore été publiés. Attendez la prochaine publication&nbsp;: les
          prévisions reviendront dès que les derniers prix seront disponibles.
        </p>
      ) : (
        <>
          <ChiffresCles chiffres={data.chiffres} lignes={data.lignes} />
          <div className="grid gap-8 lg:grid-cols-[minmax(0,7fr)_minmax(0,5fr)]">
            <ListeASurveiller
              lignes={data.lignes}
              alertes={data.chiffres.alertes}
              hrefTout={avecReunion("/marches", reunionPortee)}
              etat={data.etat.etat}
            />
            <ApercuCarte href={avecReunion("/carte", reunionPortee)} marches={data.chiffres.marches_suivis} />
          </div>
        </>
      )}
    </div>
  );
}
