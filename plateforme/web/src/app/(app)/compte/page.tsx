import { CompteContenu } from "@/components/compte/CompteContenu";
import { MessageEtat } from "@/components/reunion/MessageEtat";
import { apiServeur, siIndisponible } from "@/lib/api/serveur";
import { chargerFavoris } from "@/lib/favoris-serveur";

export const metadata = { title: "Mon compte" };

export default async function PageCompte() {
  const api = await apiServeur();
  const [moi, favoris] = await Promise.all([api.GET("/api/v1/moi").catch(siIndisponible), chargerFavoris()]);
  if (!moi?.data) {
    return (
      <MessageEtat
        titre="Compte indisponible"
        texte="Service momentanément indisponible, réessayez."
        lien={{ href: "/compte", libelle: "Recharger la page" }}
      />
    );
  }
  return (
    <div className="space-y-8">
      <header className="space-y-1">
        <h1 className="text-3xl leading-tight font-bold tracking-tight md:text-4xl">Mon compte</h1>
        <p className="text-base text-texte-doux">{moi.data.courriel}</p>
      </header>
      <CompteContenu compte={moi.data} favoris={favoris} />
    </div>
  );
}
