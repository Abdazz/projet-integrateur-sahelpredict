import { ContenuMethode, type MethodePartielle } from "@/components/methode/ContenuMethode";
import { MessageEtat } from "@/components/reunion/MessageEtat";
import { apiServeur, siIndisponible } from "@/lib/api/serveur";

export const metadata = { title: "Méthode" };

export default async function PageMethode() {
  const api = await apiServeur();
  const reponse = await api.GET("/api/v1/methode").catch(siIndisponible);
  const m = reponse?.data as MethodePartielle | undefined;
  if (!m || typeof m !== "object") {
    return (
      <MessageEtat
        titre="Méthode indisponible"
        texte="Service momentanément indisponible, réessayez."
        lien={{ href: "/methode", libelle: "Recharger la page" }}
      />
    );
  }
  return <ContenuMethode methode={m} />;
}
