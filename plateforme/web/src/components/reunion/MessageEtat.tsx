import Link from "next/link";

/** Message pleine page des états sans données (service indisponible, réunion introuvable...). */
export function MessageEtat({
  titre,
  texte,
  lien,
}: {
  titre: string;
  texte: string;
  lien?: { href: string; libelle: string };
}) {
  return (
    <div role="alert" className="max-w-2xl space-y-3 rounded-lg border border-bordure border-l-[6px] border-l-donnee-alerte bg-surface p-5">
      <h1 className="text-2xl font-bold">{titre}</h1>
      <p className="text-base leading-7">{texte}</p>
      {lien ? (
        <p>
          <Link href={lien.href} className="font-bold text-marque underline underline-offset-4">
            {lien.libelle}
          </Link>
        </p>
      ) : null}
    </div>
  );
}
