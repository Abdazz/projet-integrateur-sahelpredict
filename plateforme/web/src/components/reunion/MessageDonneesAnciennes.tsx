/**
 * Texte d'une page dont la réunion est en « données trop anciennes » : ce n'est pas l'absence d'une
 * publication du mois, c'est un dernier prix publié trop lointain pour la réunion demandée.
 * `retour` : ce qui reviendra (« les prévisions reviendront », « la carte reviendra »...).
 */
export function MessageDonneesAnciennes({ retour }: { retour: string }) {
  return (
    <p className="max-w-2xl text-base leading-7">
      Les derniers prix publiés datent de trop longtemps pour cette réunion. Attendez la prochaine publication
      {" "}: {retour} dès que les derniers prix seront disponibles.
    </p>
  );
}
