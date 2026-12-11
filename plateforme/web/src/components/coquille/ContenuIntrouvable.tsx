import Link from "next/link";

/**
 * Contenu de la page 404, commun aux deux cadres : dans la coquille de l'application (adresse inconnue ou
 * espace réservé, pour un compte connecté) et seul (racine). Même texte partout : une page réservée ne se
 * distingue pas d'une page qui n'existe pas.
 */
export function ContenuIntrouvable() {
  return (
    <div className="max-w-2xl space-y-3">
      <h1 className="text-3xl leading-tight font-bold tracking-tight md:text-4xl">Page introuvable</h1>
      <p className="text-base leading-7">
        L&apos;adresse demandée ne correspond à aucune page de SahelPredict. Vérifiez-la, ou repartez de l&apos;accueil.
      </p>
      <p>
        <Link href="/" className="font-bold text-marque underline underline-offset-4">
          Revenir à l&apos;accueil
        </Link>
      </p>
    </div>
  );
}
