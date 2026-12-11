import type { components } from "@/lib/api/types";
import { TableMesures } from "./TableMesures";

type Region = components["schemas"]["RegionSuivie"];
type Cereale = components["schemas"]["CerealeSuivie"];

/** Mesures cumulées par région puis par céréale (libellés de l'API). */
export function Ventilation({ regions, cereales }: { regions: Region[]; cereales: Cereale[] }) {
  return (
    <>
      <section aria-labelledby="titre-regions" className="space-y-3">
        <h2 id="titre-regions" className="text-xl font-bold">
          Par région
        </h2>
        <TableMesures
          legende="Suivi par région"
          entete="Région"
          lignes={regions.map((r) => ({ cle: r.region, titre: r.region_libelle, mesures: r }))}
        />
      </section>
      <section aria-labelledby="titre-cereales" className="space-y-3">
        <h2 id="titre-cereales" className="text-xl font-bold">
          Par céréale
        </h2>
        <TableMesures
          legende="Suivi par céréale"
          entete="Céréale"
          lignes={cereales.map((c) => ({ cle: c.cereale, titre: c.cereale_libelle, mesures: c }))}
        />
      </section>
    </>
  );
}
