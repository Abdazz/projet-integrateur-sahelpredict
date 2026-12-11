import { render, screen, within } from "@testing-library/react";
import { describe, expect, test } from "vitest";
import type { components } from "@/lib/api/types";
import { VueEnsemble } from "./VueEnsemble";

type Apercu = components["schemas"]["ApercuSortie"];
type Publication = components["schemas"]["PublicationAdmin"];
type Travail = components["schemas"]["TravailSortie"];

const NBSP = " ";

type Decompte = NonNullable<Apercu["notifications_derniere_publication"]>;

/** Décompte des courriels tel que l'API le renvoie (libellés compris). */
function decompte(partiel: Partial<Decompte>): Decompte {
  return {
    envoyees: 0,
    en_attente: 0,
    echec: 0,
    ignorees: 0,
    relancables: 0,
    libelles: { envoyees: "Envoyés", en_attente: "En attente", echec: "En échec", ignorees: "Ignorés" },
    ...partiel,
  };
}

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
    courriels_actifs: true,
    message_courriels: null,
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
    render(<VueEnsemble apercu={apercu({ notifications_derniere_publication: decompte({ envoyees: 12, ignorees: 1 }) })} />);
    const c = carte("Courriels de la dernière publication");
    const texte = c.textContent ?? "";
    expect(texte).toContain(`Envoyés${NBSP}:12`);
    expect(texte).toContain(`En attente${NBSP}:0`);
    expect(texte).toContain(`En échec${NBSP}:0`);
    expect(texte).toContain(`Ignorés${NBSP}:1`);
    expect(texte).not.toContain("taches.envoyer_notifications");
    expect(texte).not.toContain("définitifs");
  });

  test("courriels : libellés des statuts fournis par l'API, dans son ordre", () => {
    const libelles = { envoyees: "Remis", en_attente: "À envoyer", echec: "Refusés", ignorees: "Sautés" };
    render(<VueEnsemble apercu={apercu({ notifications_derniere_publication: decompte({ envoyees: 3, libelles }) })} />);
    const termes = within(carte("Courriels de la dernière publication"))
      .getAllByRole("term")
      .map((t) => t.textContent);
    expect(termes).toEqual([`Remis${NBSP}:`, `À envoyer${NBSP}:`, `Refusés${NBSP}:`, `Sautés${NBSP}:`]);
  });

  test("courriels : la commande de relance s'affiche s'il reste des courriels relançables", () => {
    render(
      <VueEnsemble apercu={apercu({ notifications_derniere_publication: decompte({ envoyees: 10, echec: 2, relancables: 2 }) })} />,
    );
    const texte = carte("Courriels de la dernière publication").textContent ?? "";
    expect(texte).toContain(`Relance${NBSP}: python -m taches.envoyer_notifications (3 tentatives au plus par courriel)`);
    expect(texte).not.toContain("définitifs");
  });

  test("courriels : la commande s'affiche aussi quand des envois sont seulement en attente", () => {
    render(
      <VueEnsemble apercu={apercu({ notifications_derniere_publication: decompte({ envoyees: 10, en_attente: 2, relancables: 2 }) })} />,
    );
    expect(carte("Courriels de la dernière publication").textContent).toContain("taches.envoyer_notifications");
  });

  test("courriels : échecs définitifs (3 tentatives) : pas de commande de relance, une note", () => {
    render(
      <VueEnsemble apercu={apercu({ notifications_derniere_publication: decompte({ envoyees: 10, echec: 2, relancables: 0 }) })} />,
    );
    const c = carte("Courriels de la dernière publication");
    expect(c.textContent).not.toContain("taches.envoyer_notifications");
    expect(c).toHaveTextContent("Échecs définitifs après 3 tentatives (aucune relance possible).");
  });

  test("courriels : relance et échecs définitifs mêlés : la commande seule", () => {
    render(
      <VueEnsemble
        apercu={apercu({ notifications_derniere_publication: decompte({ en_attente: 1, echec: 2, relancables: 1 }) })}
      />,
    );
    const texte = carte("Courriels de la dernière publication").textContent ?? "";
    expect(texte).toContain("taches.envoyer_notifications");
    expect(texte).not.toContain("définitifs");
  });

  test("courriels désactivés : message de l'API dans la carte, commande de relance masquée", () => {
    render(
      <VueEnsemble
        apercu={apercu({
          courriels_actifs: false,
          message_courriels: "Message de l'API : courriels non en service.",
          notifications_derniere_publication: decompte({ envoyees: 10, en_attente: 2, echec: 1, relancables: 3 }),
        })}
      />,
    );
    const c = carte("Courriels de la dernière publication");
    expect(within(c).getByRole("status")).toHaveTextContent("Message de l'API : courriels non en service.");
    expect(c.textContent).not.toContain("taches.envoyer_notifications");
    expect(c.textContent).not.toContain("définitifs");
  });

  test("courriels désactivés, aucune publication notifiée : le message remplace « Aucun courriel »", () => {
    render(<VueEnsemble apercu={apercu({ courriels_actifs: false, message_courriels: "Message de l'API." })} />);
    const c = carte("Courriels de la dernière publication");
    expect(c).toHaveTextContent("Message de l'API.");
    expect(c).not.toHaveTextContent("Aucun courriel pour la dernière publication.");
  });

  test("courriels en service : aucun message d'état", () => {
    render(<VueEnsemble apercu={apercu({ notifications_derniere_publication: decompte({ envoyees: 1 }) })} />);
    expect(within(carte("Courriels de la dernière publication")).queryByRole("status")).toBeNull();
  });

  test("courriels : aucune donnée pour la dernière publication", () => {
    render(<VueEnsemble apercu={apercu()} />);
    expect(carte("Courriels de la dernière publication")).toHaveTextContent("Aucun courriel pour la dernière publication.");
  });
});
