/** Contrôles de saisie des formulaires d'accès (messages en français, affichés sous le champ). */

export const LONGUEUR_MIN_MOT_DE_PASSE = 12;

const MOTIF_COURRIEL = /^[^\s@]+@[^\s@]+\.[^\s@]{2,}$/;

export function erreurObligatoire(valeur: string): string | undefined {
  return valeur.trim() === "" ? "Renseignez ce champ." : undefined;
}

export function erreurCourriel(valeur: string): string | undefined {
  if (valeur.trim() === "") return "Renseignez votre adresse de courriel.";
  if (!MOTIF_COURRIEL.test(valeur.trim())) {
    return "Saisissez une adresse valide, par exemple prenom.nom@organisation.org.";
  }
  return undefined;
}

export function erreurMotDePasseNouveau(valeur: string): string | undefined {
  if (valeur === "") return "Choisissez un mot de passe.";
  if (valeur.length < LONGUEUR_MIN_MOT_DE_PASSE) {
    return `Le mot de passe doit comporter au moins ${LONGUEUR_MIN_MOT_DE_PASSE} caractères (il en compte ${valeur.length}).`;
  }
  return undefined;
}

/** Donne le focus au premier champ en erreur (par nom), pour guider la correction au clavier. */
export function focaliserPremiereErreur(formulaire: HTMLFormElement, noms: string[]): void {
  for (const nom of noms) {
    const champ = formulaire.elements.namedItem(nom);
    if (champ instanceof HTMLElement) {
      champ.focus();
      return;
    }
  }
}
