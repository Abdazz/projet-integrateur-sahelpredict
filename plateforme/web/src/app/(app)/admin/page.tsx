import { notFound } from "next/navigation";
import { VueEnsemble } from "@/components/admin/VueEnsemble";
import { MessageEtat } from "@/components/reunion/MessageEtat";
import { exigerAdministrateur } from "@/lib/admin-serveur";
import { apiServeur, siIndisponible } from "@/lib/api/serveur";

/**
 * Titre calculé après la garde : un `metadata` statique serait envoyé même avec la page 404 et
 * révélerait l'espace d'administration à un non-administrateur.
 */
export async function generateMetadata() {
  await exigerAdministrateur();
  return { title: "Administration" };
}

export default async function VueEnsembleAdministration() {
  // La mise en page n'est pas rejouée à chaque navigation : la page vérifie le rôle elle aussi.
  await exigerAdministrateur();
  const api = await apiServeur();
  const r = await api.GET("/api/v1/admin/apercu").catch(siIndisponible);
  // Rôle retiré entre-temps : même réponse qu'une page inexistante.
  if (r?.response.status === 403 || r?.response.status === 404) notFound();
  if (!r?.data) {
    return (
      <MessageEtat
        titre="Vue d'ensemble indisponible"
        texte="Service momentanément indisponible, réessayez."
        lien={{ href: "/admin", libelle: "Recharger la page" }}
      />
    );
  }
  return <VueEnsemble apercu={r.data} />;
}
