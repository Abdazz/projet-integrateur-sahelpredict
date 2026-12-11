import { render, screen, within } from "@testing-library/react";
import { describe, expect, test } from "vitest";
import type { components } from "@/lib/api/types";
import { VueEnsemble } from "./VueEnsemble";

type Apercu = components["schemas"]["ApercuSortie"];
type Publication = components["schemas"]["PublicationAdmin"];
type Travail = components["schemas"]["TravailSortie"];

const NBSP = " ";

function publication(partiel: Partial<Publication>): Publication {
  return {
    id: 7,
    statut: "publiee",
    source: "calcul",
    methode: "modele",
    mois_origine: "2026-10",
    cree_le: "2026-12-10T09:00:00Z",
    publiee_le: "2026-12-11T14:05:00Z",
    abandonnee_le: null,
    auteur_libelle: "Awa Ouédraogo",
    publiee_par_libelle: "Issa Sawadogo",
    version_modele: "1.0",
    commit: "abc1234",
    empreinte_modele: null,
    empreinte_donnees: null,
    travail_id: null,
    statut_libelle: "Publiée",
    source_libelle: "Calcul",
    methode_libelle: "Modèle",
    ...partiel,
  };
}

function travail(partiel: Partial<Travail>): Travail {
  return {
    id: 3,
    statut: "en_cours",
    interrompu: false,
    source: "hdx",
    debut: "2026-12-11T08:30:00Z",
    fin: null,
    cree_par_libelle: "Awa Ouédraogo",
    publication_id: null,
    etapes: [
      { code: "telechargement", statut: "termine", message: null, debut: null, fin: null, libelle: "Téléchargement", statut_libelle: "Terminée" },
      { code: "nettoyage", statut: "en_cours", message: null, debut: null, fin: null, libelle: "Nettoyage des données", statut_libelle: "En cours" },
    ],
    statut_libelle: "En cours",
    source_libelle: "Téléchargement depuis HDX",
    ...partiel,
  };
}

function apercu(partiel: Partial<Apercu> = {}): Apercu {
  return {
    demandes_en_attente: 3,
    suppressions_demandees: 1,
    derniere_publication: publication({}),
    brouillon: null,
    travail_en_cours: null,
    notifications_derniere_publication: null,
    bandeau: {
      etat: "suivi_insuffisant",
      grandeur: "modele",
      message: "Message du bandeau, venu de l'API.",
      sous_surveillance: false,
      erreur_modele_3m: null,
      erreur_reference_3m: null,
      mois_de_suivi: 0,
      seuil_alerte_pct: null,
      methode_intervalle: null,
    },
    mois_reunion: "2026-12",
    ...partiel,
  };
}

const carte = (titre: string) => screen.getByRole("region", { name: titre });

describe("VueEnsemble", () => {
  test("demandes d'accès : nombre et lien vers la liste filtrée", () => {
    render(<VueEnsemble apercu={apercu()} />);
    const c = carte("Demandes d'accès en attente");
    expect(c).toHaveTextContent("3 demandes");
    expect(within(c).getByRole("link")).toHaveAttribute("href", "/admin/comptes?statut=en_attente");
  });

  test("demandes de suppression : nombre (singulier) et lien", () => {
    render(<VueEnsemble apercu={apercu()} />);
    const c = carte("Demandes de suppression");
    expect(c).toHaveTextContent("1 compte");
    expect(within(c).getByRole("link")).toHaveAttribute("href", "/admin/comptes?suppression_demandee=true");
  });

  test("dernière publication : origine, date et auteur de la publication", () => {
    render(<VueEnsemble apercu={apercu()} />);
    const texte = carte("Dernière publication").textContent ?? "";
    expect(texte).toContain("octobre 2026");
    expect(texte).toContain(`11 décembre 2026 à 14${NBSP}h${NBSP}05`);
    expect(texte).toContain("Issa Sawadogo");
    expect(within(carte("Dernière publication")).getByRole("link")).toHaveAttribute("href", "/admin/publications/7");
  });

  test("aucune publication : message, pas de lien", () => {
    render(<VueEnsemble apercu={apercu({ derniere_publication: null })} />);
    const c = carte("Dernière publication");
    expect(c).toHaveTextContent("Aucune prévision publiée.");
    expect(within(c).queryByRole("link")).toBeNull();
  });

  test("brouillon à relire : lien vers sa page de relecture (prioritaire sur le travail)", () => {
    const brouillon = publication({ id: 9, statut: "brouillon", publiee_le: null, publiee_par_libelle: null, mois_origine: "2026-11" });
    render(<VueEnsemble apercu={apercu({ brouillon, travail_en_cours: travail({}) })} />);
    const c = carte("Brouillon à relire");
    expect(c).toHaveTextContent("novembre 2026");
    expect(within(c).getByRole("link", { name: "Relire le brouillon" })).toHaveAttribute("href", "/admin/publications/9");
    expect(screen.queryByRole("region", { name: "Préparation en cours" })).toBeNull();
  });

  test("préparation en cours : statut et étape courante (libellés de l'API), lien vers les publications", () => {
    render(<VueEnsemble apercu={apercu({ travail_en_cours: travail({}) })} />);
    const c = carte("Préparation en cours");
    expect(c).toHaveTextContent("En cours");
    expect(c).toHaveTextContent("Nettoyage des données");
    expect(within(c).getByRole("link", { name: "Suivre la préparation" })).toHaveAttribute("href", "/admin/publications");
  });

  test("préparation interrompue : titre explicite", () => {
    render(
      <VueEnsemble apercu={apercu({ travail_en_cours: travail({ statut: "echec", interrompu: true, statut_libelle: "Échec" }) })} />,
    );
    expect(carte("Préparation interrompue")).toHaveTextContent("Échec");
  });

  test("rien en cours : lien « Préparer une publication »", () => {
    render(<VueEnsemble apercu={apercu()} />);
    expect(screen.getByRole("link", { name: "Préparer une publication" })).toHaveAttribute("href", "/admin/publications");
  });

  test("bandeau de la réunion du mois : composant du lot 1, message de l'API", () => {
    render(<VueEnsemble apercu={apercu()} />);
    expect(screen.getByRole("heading", { name: "Bandeau de la réunion de décembre 2026" })).toBeInTheDocument();
    expect(screen.getByRole("status")).toHaveTextContent("Message du bandeau, venu de l'API.");
  });

  test("état « données trop anciennes » transmis tel quel au bandeau", () => {
    const a = apercu();
    render(<VueEnsemble apercu={{ ...a, bandeau: { ...a.bandeau!, etat: "donnees_trop_anciennes", message: "Données trop anciennes." } }} />);
    expect(screen.getByRole("status")).toHaveAttribute("data-etat", "donnees_trop_anciennes");
  });

  test("aucune publication ne couvre la réunion : pas de bandeau, phrase explicative", () => {
    render(<VueEnsemble apercu={apercu({ bandeau: null })} />);
    expect(screen.queryByRole("status")).toBeNull();
    expect(screen.getByText(/Aucune publication ne couvre la réunion de décembre 2026/)).toBeInTheDocument();
  });

  test("courriels de la dernière publication : décomptes, sans commande de relance quand rien n'est à renvoyer", () => {
    render(
      <VueEnsemble
        apercu={apercu({ notifications_derniere_publication: { envoyees: 12, en_attente: 0, echec: 0, ignorees: 1 } })}
      />,
    );
    const c = carte("Courriels de la dernière publication");
    const texte = c.textContent ?? "";
    expect(texte).toContain(`Envoyés${NBSP}:12`);
    expect(texte).toContain(`En attente${NBSP}:0`);
    expect(texte).toContain(`En échec${NBSP}:0`);
    expect(texte).toContain(`Ignorés${NBSP}:1`);
    expect(texte).not.toContain("taches.envoyer_notifications");
  });

  test("courriels : la commande de relance s'affiche s'il y a des échecs", () => {
    render(
      <VueEnsemble
        apercu={apercu({ notifications_derniere_publication: { envoyees: 10, en_attente: 0, echec: 2, ignorees: 0 } })}
      />,
    );
    expect(carte("Courriels de la dernière publication").textContent).toContain(
      `Relance${NBSP}: python -m taches.envoyer_notifications (3 tentatives au plus par courriel)`,
    );
  });

  test("courriels : la commande s'affiche aussi quand des envois sont seulement en attente", () => {
    render(
      <VueEnsemble
        apercu={apercu({ notifications_derniere_publication: { envoyees: 10, en_attente: 2, echec: 0, ignorees: 0 } })}
      />,
    );
    expect(carte("Courriels de la dernière publication").textContent).toContain("taches.envoyer_notifications");
  });

  test("courriels : aucune donnée pour la dernière publication", () => {
    render(<VueEnsemble apercu={apercu()} />);
    expect(carte("Courriels de la dernière publication")).toHaveTextContent("Aucun courriel pour la dernière publication.");
  });
});
