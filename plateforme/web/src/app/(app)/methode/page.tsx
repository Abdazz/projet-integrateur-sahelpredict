import { MessageEtat } from "@/components/reunion/MessageEtat";
import { apiServeur } from "@/lib/api/serveur";
import { formatMois, formatNombre, formatPct } from "@/lib/format";

export const metadata = { title: "Méthode" };

type Section = { titre: string; paragraphes: string[] };
type Intervalle = [number, number];
type Validation = {
  protocole: string;
  mae_h3: number;
  reference_h3: number;
  plis_gagnes_h3: number;
  mae_h4: number;
  reference_h4: number;
  plis_gagnes_h4: number;
};
type Test = {
  statut: string;
  mae_h3: number;
  ic95_mae_h3: Intervalle;
  naive_corrigee_h3: number;
  naive_h3: number;
  gain_sur_naive_corrigee_h3: { valeur: number; ic95: Intervalle };
  mae_h4: number;
  naive_corrigee_h4: number;
  couverture_intervalle_80_h3: number;
  largeur_intervalle_80_h3: number;
  alertes_h3: { rappel: number; precision: number; alertes: number; evenements: number; vrais_positifs: number };
};
type Methode = {
  titre: string;
  sections: Section[];
  modele: { nom: string; version: string; date_entrainement: string; description: string };
  performances: { validation: Validation; test: Test };
  alerte: { definition: string; evenement_vise: string; seuils: { h3: number; h4: number } };
  donnees: { source: string; periode: [string, string]; marches: number; regions: string[] };
};

const n2 = (x: number) => formatNombre(x, 2);
const pct = (x: number) => `${formatNombre(x * 100, 1)} %`;
const ic = (i: Intervalle) => `[${formatNombre(i[0], 2)} ; ${formatNombre(i[1], 2)}]`;
const dateFr = (iso: string) => iso.split("-").reverse().join("/");

const identifiant = (titre: string) =>
  /confiance/i.test(titre)
    ? "fiabilite"
    : titre
        .normalize("NFD")
        .replace(/[̀-ͯ]/g, "")
        .toLowerCase()
        .replace(/[^a-z0-9]+/g, "-")
        .replace(/^-|-$/g, "");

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

export default async function PageMethode() {
  const api = await apiServeur();
  const reponse = await api.GET("/api/v1/methode").catch(() => null);
  const m = (reponse?.data ?? null) as Methode | null;
  if (!m) {
    return (
      <MessageEtat
        titre="Méthode indisponible"
        texte="Service momentanément indisponible, réessayez."
        lien={{ href: "/methode", libelle: "Recharger la page" }}
      />
    );
  }
  const { validation: v, test: t } = m.performances;
  const al = t.alertes_h3;

  return (
    <div className="grid gap-10 lg:grid-cols-[14rem_minmax(0,1fr)]">
      <nav aria-label="Sommaire de la page" className="lg:sticky lg:top-6 lg:self-start">
        <p className="mb-2 text-sm font-bold">Sur cette page</p>
        <ol className="space-y-1 text-sm">
          {m.sections.map((s) => (
            <li key={s.titre}>
              <a href={`#${identifiant(s.titre)}`} className="inline-block py-1 text-marque underline underline-offset-4">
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
        <header className="space-y-3">
          <h1 className="text-3xl leading-tight font-bold tracking-tight md:text-4xl">{m.titre}</h1>
          <p className="text-base leading-7 text-texte-doux">
            Modèle version {m.modele.version}, entraîné le {dateFr(m.modele.date_entrainement)}. Données : {m.donnees.source}.
          </p>
        </header>

        {m.sections.map((s) => (
          <section key={s.titre} id={identifiant(s.titre)} aria-labelledby={`t-${identifiant(s.titre)}`} className="scroll-mt-6 space-y-3">
            <h2 id={`t-${identifiant(s.titre)}`} className="text-2xl leading-snug font-bold">
              {s.titre}
            </h2>
            {s.paragraphes.map((p) => (
              <p key={p} className="text-base leading-7">
                {p}
              </p>
            ))}
          </section>
        ))}

        <section id="en-chiffres" aria-labelledby="t-chiffres" className="scroll-mt-6 space-y-5">
          <h2 id="t-chiffres" className="text-2xl leading-snug font-bold">
            Les chiffres du modèle
          </h2>
          <p className="text-base leading-7">
            Erreur moyenne absolue (MAE), en FCFA par kilogramme : plus elle est basse, meilleure est la prévision.
            Chiffres lus dans la fiche du modèle.
          </p>

          <Tableau
            legende={`Validation chronologique (${v.protocole})`}
            colonnes={["Méthode", "À 3 mois", "À 4 mois"]}
            lignes={[
              ["Modèle", n2(v.mae_h3), n2(v.mae_h4)],
              ["Règle de référence (naïve corrigée)", n2(v.reference_h3), n2(v.reference_h4)],
              ["Plis où le modèle fait mieux (sur 7)", String(v.plis_gagnes_h3), String(v.plis_gagnes_h4)],
            ]}
          />

          <Tableau
            legende="Test d'octobre 2025 à septembre 2026"
            colonnes={["Méthode", "À 3 mois", "À 4 mois"]}
            lignes={[
              ["Modèle", n2(t.mae_h3), n2(t.mae_h4)],
              ["Règle de référence (naïve corrigée)", n2(t.naive_corrigee_h3), n2(t.naive_corrigee_h4)],
              ["Naïve (dernier prix publié)", n2(t.naive_h3), "non calculée"],
            ]}
          />
          <p className="text-sm leading-6 text-texte-doux">
            {t.statut.charAt(0).toUpperCase() + t.statut.slice(1)}. À 3 mois, intervalle de confiance à 95 % de la MAE du
            modèle : {ic(t.ic95_mae_h3)} ; gain sur la règle de référence : {n2(m.performances.test.gain_sur_naive_corrigee_h3.valeur)}{" "}
            FCFA/kg, intervalle {ic(t.gain_sur_naive_corrigee_h3.ic95)}.
          </p>

          <Tableau
            legende="Intervalle à 80 % et alerte « risque de hausse », test à 3 mois"
            colonnes={["Mesure", "Valeur"]}
            lignes={[
              ["Part des prix réels dans l'intervalle", pct(t.couverture_intervalle_80_h3)],
              ["Largeur moyenne de l'intervalle", `${formatNombre(t.largeur_intervalle_80_h3, 1)} FCFA/kg`],
              ["Seuil d'alerte à 3 mois", formatPct(m.alerte.seuils.h3 * 100).replace("+", "")],
              ["Seuil d'alerte à 4 mois", formatPct(m.alerte.seuils.h4 * 100).replace("+", "")],
              ["Hausses réelles de plus de 20 % repérées", `${al.vrais_positifs} sur ${al.evenements} (${pct(al.rappel)})`],
              ["Alertes justes", `${al.vrais_positifs} sur ${al.alertes} (${pct(al.precision)})`],
            ]}
          />

          <p className="text-sm leading-6 text-texte-doux">
            Données : {m.donnees.marches} marchés, de {formatMois(m.donnees.periode[0])} à {formatMois(m.donnees.periode[1])}, dans {m.donnees.regions.length}{" "}
            régions : {m.donnees.regions.join(", ")}.
          </p>
          <p className="text-sm leading-6 text-texte-doux">
            Composition du modèle : {m.modele.description}.
          </p>
        </section>
      </article>
    </div>
  );
}
