import Link from "next/link";
import { BandeauConfiance } from "@/components/reunion/BandeauConfiance";
import { MessageEtat } from "@/components/reunion/MessageEtat";
import { SelectionMois } from "@/components/selection/SelectionMois";
import { formatMois } from "@/lib/format";
import { chargerReunion } from "@/lib/reunion-serveur";

export const metadata = { title: "Ma sélection" };

type Parametres = { searchParams: Promise<{ reunion?: string | string[] }> };

export default async function PageSelection({ searchParams }: Parametres) {
  const resultat = await chargerReunion((await searchParams).reunion, "/selection");
  if (resultat.statut === "message") {
    return <MessageEtat titre={resultat.titre} texte={resultat.texte} lien={resultat.lien} />;
  }
  const { data, api, demande } = resultat;
  const [selection, historique] = await Promise.all([
    api
      .GET("/api/v1/selections/{mois_reunion}", { params: { path: { mois_reunion: data.mois_reunion } } })
      .catch(() => null),
    api.GET("/api/v1/selections").catch(() => null),
  ]);
  if (!selection?.data) {
    return (
      <MessageEtat
        titre="Sélection indisponible"
        texte="Votre sélection n'a pas pu être chargée. Réessayez dans un instant."
        lien={{ href: "/selection", libelle: "Recharger la page" }}
      />
    );
  }
  const precedents = (historique?.data ?? []).filter((h) => h.mois_reunion !== data.mois_reunion);
  const mois = formatMois(data.mois_reunion);

  return (
    <div className="space-y-8">
      <header className="space-y-1">
        <h1 className="text-3xl leading-tight font-bold tracking-tight md:text-4xl">Ma sélection</h1>
        <p className="text-base text-texte-doux">
          Marchés retenus pour la réunion de {mois}, prévisions pour {formatMois(data.mois_cible)}. Visible de vous seul.
        </p>
      </header>

      <BandeauConfiance etat={data.etat} />

      <SelectionMois
        key={data.mois_reunion}
        moisReunion={data.mois_reunion}
        libelleMois={mois}
        elements={selection.data}
        lignes={data.lignes}
        reference={data.etat.etat === "reference"}
        reunion={demande}
      />

      {precedents.length > 0 ? (
        <section aria-labelledby="historique" className="space-y-3">
          <h2 id="historique" className="text-xl font-bold">
            Sélections des autres réunions
          </h2>
          <ul className="grid gap-2 sm:grid-cols-2 lg:grid-cols-3">
            {precedents.map((h) => (
              <li key={h.mois_reunion}>
                <Link
                  href={`/selection?reunion=${h.mois_reunion}`}
                  className="flex items-center justify-between gap-3 rounded-lg border border-bordure bg-surface px-4 py-3 text-base hover:bg-fond focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-marque"
                >
                  <span className="font-bold text-marque underline underline-offset-4">{formatMois(h.mois_reunion)}</span>
                  <span className="text-sm text-texte-doux">
                    {h.nombre} {h.nombre > 1 ? "lignes" : "ligne"}
                  </span>
                </Link>
              </li>
            ))}
          </ul>
        </section>
      ) : null}
    </div>
  );
}
