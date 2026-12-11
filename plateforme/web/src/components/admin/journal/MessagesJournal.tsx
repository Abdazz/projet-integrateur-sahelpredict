import Link from "next/link";
import { adresseJournal, type ParametresJournal } from "@/lib/admin/journal";

/** Page demandée au-delà de la dernière : message et lien vers la dernière page. */
export function PageHorsLimite({ parametres, pages }: { parametres: ParametresJournal; pages: number }) {
  return (
    <p role="status" className="max-w-2xl text-base leading-7">
      La page {parametres.page} n&apos;existe pas : il n&apos;y a que {pages} {pages > 1 ? "pages" : "page"}.{" "}
      <Link href={adresseJournal({ ...parametres, page: pages })} className="font-bold text-marque underline underline-offset-4">
        Aller à la dernière page
      </Link>
    </p>
  );
}

/** Filtre d'action refusé par l'API : ignoré. */
export function FiltreIgnore() {
  return (
    <p role="status" className="max-w-2xl text-base leading-7">
      L&apos;action demandée dans l&apos;adresse n&apos;existe pas : ce filtre a été ignoré.
    </p>
  );
}
