import type { ReactNode } from "react";
import { formatMois, formatNombre, formatPct } from "@/lib/format";

type Section = { titre: string; paragraphes: string[] };
type Intervalle = [number, number];
type Validation = {
  protocole?: string;
  mae_h3?: number;
  reference_h3?: number;
  plis_gagnes_h3?: number;
  mae_h4?: number;
  reference_h4?: number;
  plis_gagnes_h4?: number;
};
type Test = {
  statut?: string;
  periode?: string;
  mae_h3?: number;
  ic95_mae_h3?: Intervalle;
  naive_corrigee_h3?: number;
  naive_h3?: number;
  gain_sur_naive_corrigee_h3?: { valeur?: number; ic95?: Intervalle };
  mae_h4?: number;
  naive_corrigee_h4?: number;
  couverture_intervalle_80_h3?: number;
  largeur_intervalle_80_h3?: number;
  alertes_h3?: { rappel?: number; precision?: number; alertes?: number; evenements?: number; vrais_positifs?: number };
};
/** Charge de GET /methode, lue avec prudence : tout champ peut manquer. */
export type MethodePartielle = {
  titre?: string;
  sections?: Section[];
  modele?: { nom?: string; version?: string; date_entrainement?: string; description?: string };
  performances?: { validation?: Validation; test?: Test };
  alerte?: { evenement_vise?: string; seuils?: { h3?: number; h4?: number } };
  donnees?: { source?: string; periode?: string[]; marches?: number; regions?: string[] };
};

const nb = (x: unknown): x is number => typeof x === "number" && Number.isFinite(x);
const tous = (...xs: unknown[]) => xs.every(nb);
const n2 = (x: number) => formatNombre(x, 2);
const pct = (x: number) => `${formatNombre(x * 100, 1)} %`;
const ic = (i: Intervalle) => `[${formatNombre(i[0], 2)} ; ${formatNombre(i[1], 2)}]`;
const intervalleValide = (i: unknown): i is Intervalle => Array.isArray(i) && i.length === 2 && i.every(nb);
const dateFr = (iso: string) => iso.split("-").reverse().join("/");
const moisSur = (m: unknown) => (typeof m === "string" && /^\d{4}-(0[1-9]|1[0-2])$/.test(m) ? formatMois(m) : null);

/** Identifiant d'ancre d'une section. La section sur la fiabilité porte l'ancre `fiabilite` (lien du bandeau), celle du lot final `lot-final` (lien du suivi). */
export function identifiantSection(titre: string): string {
  if (/confiance|fiabilit/i.test(titre)) return "fiabilite";
  // Ancre de la page de suivi (`/methode#lot-final`) : le résultat de l'évaluation unique.
  if (/lot final/i.test(titre)) return "lot-final";
  return titre
    .normalize("NFD")
    .replace(/[̀-ͯ]/g, "")
    .toLowerCase()
    .replace(/[^a-z0-9]+/g, "-")
    .replace(/^-|-$/g, "");
}

function Tableau({ legende, colonnes, lignes }: { legende: string; colonnes: string[]; lignes: string[][] }) {
  return (
    <div className="overflow-x-auto rounded-lg border border-bordure">
      <table className="w-full border-collapse text-left text-sm">
        <caption className="border-b border-bordure bg-surface px-4 py-3 text-left text-base font-bold">{legende}</caption>
        <thead>
          <tr className="border-b border-bordure">
            {colonnes.map((c, i) => (
              <th key={c} scope="col" className={`px-4 py-2.5 font-bold ${i > 0 ? "text-right" : ""}`}>
                {c}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {lignes.map((l) => (
            <tr key={l[0]} className="border-b border-bordure/60 last:border-0">
              <th scope="row" className="px-4 py-2.5 font-normal">{l[0]}</th>
              {l.slice(1).map((v, i) => (
                <td key={i} className="px-4 py-2.5 text-right tabular-nums">{v}</td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

/** Page Méthode : les sections de l'API toujours, les chiffres seulement si leurs champs sont présents. */
export function ContenuMethode({ methode: m }: { methode: MethodePartielle }) {
  const sections = Array.isArray(m.sections) ? m.sections.filter((s) => s && typeof s.titre === "string") : [];
  const v = m.performances?.validation;
  const t = m.performances?.test;
  const al = t?.alertes_h3;
  const seuils = m.alerte?.seuils;
  const cible = /(\d+(?:[.,]\d+)?)\s*%/.exec(m.alerte?.evenement_vise ?? "")?.[1];
  const nbPlis = /(\d+)\s*plis/.exec(v?.protocole ?? "")?.[1];

  const tableaux: ReactNode[] = [];
  let manquant = false;

  if (v && tous(v.mae_h3, v.mae_h4, v.reference_h3, v.reference_h4)) {
    const lignes = [
      ["Modèle", n2(v.mae_h3!), n2(v.mae_h4!)],
      ["Règle de référence (naïve corrigée)", n2(v.reference_h3!), n2(v.reference_h4!)],
    ];
    if (tous(v.plis_gagnes_h3, v.plis_gagnes_h4)) {
      lignes.push([`Plis où le modèle fait mieux${nbPlis ? ` (sur ${nbPlis})` : ""}`, String(v.plis_gagnes_h3), String(v.plis_gagnes_h4)]);
    }
    tableaux.push(
      <Tableau
        key="v"
        legende={`Validation chronologique${v.protocole ? ` (${v.protocole})` : ""}`}
        colonnes={["Méthode", "À 3 mois", "À 4 mois"]}
        lignes={lignes}
      />,
    );
  } else manquant = true;

  if (t && tous(t.mae_h3, t.mae_h4, t.naive_corrigee_h3, t.naive_corrigee_h4)) {
    const lignes = [
      ["Modèle", n2(t.mae_h3!), n2(t.mae_h4!)],
      ["Règle de référence (naïve corrigée)", n2(t.naive_corrigee_h3!), n2(t.naive_corrigee_h4!)],
    ];
    if (nb(t.naive_h3)) lignes.push(["Naïve (dernier prix publié)", n2(t.naive_h3), "non calculée"]);
    const gain = t.gain_sur_naive_corrigee_h3;
    tableaux.push(
      <Tableau
        key="t"
        legende={`Test ${t.periode ?? "d'octobre 2025 à septembre 2026"}`}
        colonnes={["Méthode", "À 3 mois", "À 4 mois"]}
        lignes={lignes}
      />,
      <p key="tn" className="text-sm leading-6 text-texte-doux">
        {t.statut ? `${t.statut.charAt(0).toUpperCase()}${t.statut.slice(1)}. ` : ""}
        {intervalleValide(t.ic95_mae_h3) ? <>À 3 mois, intervalle de confiance à 95{" "}% de la MAE du modèle{" "}: {ic(t.ic95_mae_h3)}. </> : null}
        {gain && nb(gain.valeur) && intervalleValide(gain.ic95) ? (
          <>Gain sur la règle de référence{" "}: {n2(gain.valeur)} FCFA/kg, intervalle {ic(gain.ic95)}.</>
        ) : null}
      </p>,
    );
  } else manquant = true;

  const mesures: string[][] = [];
  if (t) {
    if (nb(t.couverture_intervalle_80_h3)) mesures.push(["Part des prix réels dans l'intervalle", pct(t.couverture_intervalle_80_h3)]);
    if (nb(t.largeur_intervalle_80_h3)) mesures.push(["Largeur moyenne de l'intervalle", `${formatNombre(t.largeur_intervalle_80_h3, 1)} FCFA/kg`]);
  }
  if (nb(seuils?.h3)) mesures.push(["Seuil d'alerte à 3 mois", formatPct(seuils.h3 * 100).replace("+", "")]);
  if (nb(seuils?.h4)) mesures.push(["Seuil d'alerte à 4 mois", formatPct(seuils.h4 * 100).replace("+", "")]);
  if (al && tous(al.vrais_positifs, al.evenements, al.rappel)) {
    mesures.push([`Hausses réelles${cible ? ` de plus de ${cible} %` : ""} repérées`, `${al.vrais_positifs} sur ${al.evenements} (${pct(al.rappel!)})`]);
  }
  if (al && tous(al.vrais_positifs, al.alertes, al.precision)) {
    mesures.push(["Alertes justes", `${al.vrais_positifs} sur ${al.alertes} (${pct(al.precision!)})`]);
  }
  if (mesures.length > 0) {
    tableaux.push(
      <Tableau key="m" legende="Intervalle à 80 % et alerte « risque de hausse »" colonnes={["Mesure", "Valeur"]} lignes={mesures} />,
    );
  } else manquant = true;

  const periode = Array.isArray(m.donnees?.periode) ? m.donnees.periode.map(moisSur) : [];
  const regions = Array.isArray(m.donnees?.regions) ? m.donnees.regions : [];
  const fiabilite = sections.find((s) => identifiantSection(s.titre) === "fiabilite");

  return (
    <div className="grid gap-10 lg:grid-cols-[14rem_minmax(0,1fr)]">
      <nav aria-label="Sommaire de la page" className="lg:sticky lg:top-6 lg:self-start">
        <p className="mb-2 text-sm font-bold">Sur cette page</p>
        <ol className="space-y-1 text-sm">
          {sections.map((s) => (
            <li key={s.titre}>
              <a href={`#${identifiantSection(s.titre)}`} className="inline-block py-1 text-marque underline underline-offset-4">
                {s.titre}
              </a>
            </li>
          ))}
          <li>
            <a href="#en-chiffres" className="inline-block py-1 text-marque underline underline-offset-4">
              Les chiffres du modèle
            </a>
          </li>
        </ol>
      </nav>

      <article className="max-w-[72ch] space-y-10">
        <header id={fiabilite ? undefined : "fiabilite"} className="space-y-3">
          <h1 className="text-3xl leading-tight font-bold tracking-tight md:text-4xl">{m.titre ?? "Méthode"}</h1>
          {m.modele?.version || m.donnees?.source ? (
            <p className="text-base leading-7 text-texte-doux">
              {m.modele?.version ? (
                <>
                  Modèle version {m.modele.version}
                  {m.modele.date_entrainement ? `, entraîné le ${dateFr(m.modele.date_entrainement)}` : ""}.{" "}
                </>
              ) : null}
              {m.donnees?.source ? <>Données{" "}: {m.donnees.source}.</> : null}
            </p>
          ) : null}
        </header>

        {sections.map((s) => {
          const id = identifiantSection(s.titre);
          return (
            <section key={s.titre} id={id} aria-labelledby={`t-${id}`} className="scroll-mt-6 space-y-3">
              <h2 id={`t-${id}`} className="text-2xl leading-snug font-bold">
                {s.titre}
              </h2>
              {(s.paragraphes ?? []).map((p) => (
                <p key={p} className="text-base leading-7">
                  {p}
                </p>
              ))}
            </section>
          );
        })}

        <section id="en-chiffres" aria-labelledby="t-chiffres" className="scroll-mt-6 space-y-5">
          <h2 id="t-chiffres" className="text-2xl leading-snug font-bold">
            Les chiffres du modèle
          </h2>
          {tableaux.length === 0 || manquant ? (
            <p className="text-base leading-7 font-bold">Chiffres indisponibles pour le moment.</p>
          ) : null}
          {tableaux.length > 0 ? (
            <>
              <p className="text-base leading-7">
                Erreur moyenne absolue (MAE), en FCFA par kilogramme{" "}: plus elle est basse, meilleure est la prévision.
                Chiffres lus dans la fiche du modèle.
              </p>
              {tableaux}
            </>
          ) : null}
          {nb(m.donnees?.marches) && regions.length > 0 ? (
            <p className="text-sm leading-6 text-texte-doux">
              Données{" "}: {m.donnees!.marches} marchés
              {periode.length === 2 && periode[0] && periode[1] ? `, de ${periode[0]} à ${periode[1]}` : ""}, dans {regions.length}{" "}
              régions{" "}: {regions.join(", ")}.
            </p>
          ) : null}
          {m.modele?.description ? (
            <p className="text-sm leading-6 text-texte-doux">Composition du modèle{" "}: {m.modele.description}.</p>
          ) : null}
        </section>
      </article>
    </div>
  );
}
