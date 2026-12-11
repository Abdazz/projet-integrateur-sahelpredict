import type { ReactNode } from "react";
import { NavigationAdmin } from "@/components/admin/NavigationAdmin";
import { exigerAdministrateur } from "@/lib/admin-serveur";

/**
 * Espace d'administration : garde côté serveur (404 pour tout compte non administrateur), puis
 * navigation propre à l'espace. Chaque page rappelle aussi `exigerAdministrateur()` : une mise en page
 * n'est pas rejouée à chaque navigation. Pas de `loading.tsx` ici : le 404 doit partir avant le flux.
 */
export default async function MiseEnPageAdministration({ children }: { children: ReactNode }) {
  await exigerAdministrateur();
  return (
    <div className="space-y-8">
      <NavigationAdmin />
      {children}
    </div>
  );
}
