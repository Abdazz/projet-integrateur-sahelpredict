import Link from "next/link";
import { MessageEtat } from "@/components/reunion/MessageEtat";
import { TableauSuivi } from "@/components/suivi/TableauSuivi";
import { TableMesures } from "@/components/suivi/TableMesures";
import { Ventilation } from "@/components/suivi/Ventilation";
import { apiServeur, siIndisponible } from "@/lib/api/serveur";
import { formatMois } from "@/lib/format";
import { HORIZONS_SUIVI, horizonSuivi } from "@/lib/suivi";

export const metadata = { title: "Suivi des prévisions" };

const NBSP = " ";

type Parametres = { searchParams: Promise<{ horizon?: string | string[] }> };

export default async function PageSuivi({ searchParams }: Parametres) {
  const horizon = horizonSuivi((await searchParams).horizon);
  const api = await apiServeur();
  const r = await api.GET("/api/v1/suivi", { params: { query: { horizon } } }).catch(siIndisponible);
  if (!r?.data) {
    return (
      <MessageEtat
        titre="Suivi indisponible"
        texte="Service momentanément indisponible, réessayez."
        lien={{ href: `/suivi?horizon=${horizon}`, libelle: "Recharger la page" }}
      />
    );
  }
  const s = r.data;

  return (
    <div className="space-y-8">
      <header className="space-y-3">
        <h1 className="text-3xl leading-tight font-bold tracking-tight md:text-4xl">Suivi des prévisions</h1>
        <p className="max-w-3xl text-base leading-7 text-texte-doux">
          Chaque mois dont les prix arrivent, on compare ce que le modèle avait prévu à ce qui s&apos;est passé, face à la
          règle de référence. Suivi depuis {formatMois(s.debut_suivi)}.
        </p>
        <p className="max-w-3xl text-base leading-7">
          Le bandeau de confiance se fonde sur le suivi à 3 mois{NBSP}; un mois cible sans publication archivée avant ses
          prix n&apos;est pas compté.
        </p>
        <nav aria-label="Horizon du suivi">
          <ul className="inline-flex gap-1 rounded-lg border border-bordure-forte bg-surface p-1">
            {HORIZONS_SUIVI.map((h) => (
              <li key={h}>
                <Link
                  href={`/suivi?horizon=${h}`}
                  aria-current={h === s.horizon ? "true" : undefined}
                  className={`inline-flex h-10 items-center rounded-md px-4 text-sm ${
                    h === s.horizon ? "bg-fond font-bold text-marque shadow-sm outline outline-1 outline-bordure-forte" : "text-texte hover:bg-fond"
                  }`}
                >
                  à {h} mois
                </Link>
              </li>
            ))}
          </ul>
        </nav>
      </header>

      {s.message_vide ? (
        <p className="max-w-2xl rounded-lg border border-bordure border-l-[6px] border-l-bordure-forte bg-surface p-5 text-base leading-7">
          {s.message_vide}
        </p>
      ) : (
        <>
          <section aria-labelledby="titre-mois" className="space-y-3">
            <h2 id="titre-mois" className="text-xl font-bold">
              Mois par mois
            </h2>
            <p className="max-w-3xl text-base leading-7">
              Les erreurs (MAE) sont en FCFA par kilogramme{NBSP}: plus elles sont basses, meilleure est la prévision. Une
              hausse réelle est un prix de plus de 20{NBSP}% au-dessus du dernier prix publié à l&apos;origine. Un risque de
              hausse est juste s&apos;il a été signalé et que la hausse a eu lieu, manqué si la hausse a eu lieu sans signal ;
              une fausse alerte est un signal sans hausse.
            </p>
            <TableauSuivi mois={s.mois} />
          </section>

          {s.cumul ? (
            <section aria-labelledby="titre-cumul" className="space-y-3">
              <h2 id="titre-cumul" className="text-xl font-bold">
                Cumul
              </h2>
              <TableMesures
                legende="Cumul de tous les mois suivis"
                entete="Période"
                lignes={[{ cle: "cumul", titre: `Depuis ${formatMois(s.debut_suivi)}`, mesures: s.cumul }]}
              />
            </section>
          ) : null}

          <Ventilation regions={s.par_region} cereales={s.par_cereale} />
        </>
      )}

      <section aria-labelledby="titre-lot-final" className="max-w-3xl space-y-2">
        <h2 id="titre-lot-final" className="text-xl font-bold">
          Contrôle unique d&apos;octobre 2026
        </h2>
        <p className="text-base leading-7">{s.message_lot_final}</p>
        <p>
          <Link href={s.lien_lot_final} className="font-bold text-marque underline underline-offset-4">
            Lire le résultat du lot final dans la page Méthode
          </Link>
        </p>
      </section>

      <p className="max-w-3xl text-sm leading-6 text-texte-doux">
        Prix{NBSP}: Programme alimentaire mondial (PAM), «{NBSP}Burkina Faso - Food Prices{NBSP}», diffusé sur la Humanitarian
        Data Exchange (HDX), licence CC BY-IGO.
      </p>
    </div>
  );
}
