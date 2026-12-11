import { render, screen, within } from "@testing-library/react";
import { describe, expect, test } from "vitest";
import { FiltresJournal } from "./journal/FiltresJournal";
import { FiltreIgnore, PageHorsLimite } from "./journal/MessagesJournal";
import { TableauJournal } from "./journal/TableauJournal";
import { IndicateurSurveillance } from "./IndicateurSurveillance";
import { Pagination } from "./Pagination";

const NBSP = " ";

/** Texte exact (le normaliseur de Testing Library remplace les insécables par des espaces). */
const exact = (texte: string) => (_: string, el: Element | null) => el?.children.length === 0 && el.textContent === texte;

const base = {
  code: "erreur_modele",
  nom: "Erreur du modèle",
  calcul: "MAE glissante sur les 3 derniers mois de cibles publiés",
  seuil: `plus de 30${NBSP}FCFA/kg`,
  action: "analyse des erreurs par région et par céréale",
};

describe("IndicateurSurveillance", () => {
  test("statut alerte : texte « Seuil franchi » doublé d'une icône, valeur de l'API telle quelle", () => {
    const { container } = render(
      <IndicateurSurveillance
        indicateur={{ ...base, valeur: 34.2, valeur_texte: `34,2${NBSP}FCFA/kg`, statut: "alerte", statut_libelle: "Seuil franchi" }}
      />,
    );
    expect(screen.getByText("Seuil franchi")).toBeInTheDocument();
    expect(container.querySelector('[data-niveau="alerte"] [data-icone]')).not.toBeNull();
    expect(screen.getByText(exact(`34,2${NBSP}FCFA/kg`))).toBeInTheDocument();
    expect(screen.getByText(base.calcul)).toBeInTheDocument();
    expect(screen.getByText(exact(base.seuil))).toBeInTheDocument();
    expect(screen.getByText(base.action)).toBeInTheDocument();
  });

  test("statut ok : libellé de l'API", () => {
    render(
      <IndicateurSurveillance
        indicateur={{ ...base, valeur: 21.7, valeur_texte: `21,7${NBSP}FCFA/kg`, statut: "ok", statut_libelle: "Normal" }}
      />,
    );
    expect(screen.getByText("Normal")).toBeInTheDocument();
  });

  test("indisponible : « Pas encore mesurable », aucune valeur chiffrée", () => {
    const { container } = render(
      <IndicateurSurveillance
        indicateur={{ ...base, valeur: null, valeur_texte: "Aucun mois de suivi", statut: "indisponible", statut_libelle: "Pas encore mesurable" }}
      />,
    );
    expect(screen.getByText("Pas encore mesurable")).toBeInTheDocument();
    expect(container.querySelector("[data-valeur]")).toBeNull();
    expect(container.querySelector('[data-niveau="indisponible"] [data-icone]')).not.toBeNull();
    expect(screen.getByText("Aucun mois de suivi")).toBeInTheDocument();
  });
});

describe("Pagination", () => {
  const adresse = (p: number) => `/admin/journal?page=${p}`;
  test("page 1 : pas de lien « Précédent »", () => {
    render(<Pagination nom="Pagination du journal" page={1} pages={7} adresse={adresse} />);
    expect(screen.queryByRole("link", { name: /Précédent/ })).toBeNull();
    expect(screen.getByText("Page 1 sur 7")).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Suivant, page 2" })).toHaveAttribute("href", "/admin/journal?page=2");
  });
  test("page intermédiaire : les deux liens, noms explicites", () => {
    render(<Pagination nom="Pagination du journal" page={2} pages={7} adresse={adresse} />);
    expect(screen.getByText("Page 2 sur 7")).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Précédent, page 1" })).toHaveAttribute("href", "/admin/journal?page=1");
    expect(screen.getByRole("link", { name: "Suivant, page 3" })).toBeInTheDocument();
    expect(screen.getByRole("navigation", { name: "Pagination du journal" })).toBeInTheDocument();
  });
  test("dernière page : pas de lien « Suivant »", () => {
    render(<Pagination nom="Pagination du journal" page={7} pages={7} adresse={adresse} />);
    expect(screen.queryByRole("link", { name: /Suivant/ })).toBeNull();
  });
});

describe("FiltresJournal", () => {
  const actions = [
    { valeur: "connexion_reussie", libelle: "Connexion réussie" },
    { valeur: "compte_valide", libelle: "Compte validé" },
  ];
  test("liste des actions de l'API, valeurs courantes préremplies, formulaire GET", () => {
    const { container } = render(
      <FiltresJournal parametres={{ page: 3, action: "compte_valide", du: "2026-12-01", acteur: "awa" }} actions={actions} />,
    );
    expect(container.querySelector('form[method="get"]')).toHaveAttribute("action", "/admin/journal");
    expect(screen.getByLabelText("Action")).toHaveValue("compte_valide");
    expect(screen.getByRole("option", { name: "Connexion réussie" })).toBeInTheDocument();
    expect(screen.getByLabelText("Du")).toHaveValue("2026-12-01");
    expect(screen.getByLabelText("Au")).toHaveValue("");
    expect(screen.getByLabelText("Acteur (nom ou courriel)")).toHaveValue("awa");
    expect(screen.getByRole("link", { name: "Effacer les filtres" })).toHaveAttribute("href", "/admin/journal");
  });
  test("sans filtre : pas de lien d'effacement", () => {
    render(<FiltresJournal parametres={{ page: 1 }} actions={actions} />);
    expect(screen.queryByRole("link", { name: "Effacer les filtres" })).toBeNull();
  });
});

describe("TableauJournal", () => {
  const entree = {
    id: 1,
    le: "2026-12-11T14:05:00Z",
    acteur_id: 3,
    acteur_libelle: "Admin Essai (admin@essai.local)",
    action: "connexion_echouee",
    action_libelle: "Connexion échouée",
    cible: null,
    details: { motif: "identifiants", courriel: "x@y.z" },
    ip: "172.30.0.1",
  };
  test("date française, libellés de l'API, détails lisibles, IP", () => {
    render(<TableauJournal entrees={[entree]} />);
    const ligne = screen.getByRole("row", { name: /Connexion échouée/ });
    expect(within(ligne).getByText(exact(`11 décembre 2026 à 14${NBSP}h${NBSP}05`))).toBeInTheDocument();
    expect(within(ligne).getByText("Admin Essai (admin@essai.local)")).toBeInTheDocument();
    expect(within(ligne).getByText("identifiants incorrects")).toBeInTheDocument();
    expect(within(ligne).getByText("172.30.0.1")).toBeInTheDocument();
    expect(within(ligne).getByText("aucune")).toBeInTheDocument();
  });
  test("aucune entrée : message", () => {
    render(<TableauJournal entrees={[]} />);
    expect(screen.getByText("Aucune entrée du journal ne correspond à ces critères.")).toBeInTheDocument();
  });
});

describe("messages du journal", () => {
  test("page hors limite : message avec insécable avant « : » et lien vers la dernière page", () => {
    const { container } = render(<PageHorsLimite parametres={{ page: 9, action: "compte_valide" }} pages={3} />);
    expect(container.textContent).toContain(`La page 9 n'existe pas${NBSP}: il n'y a que 3 pages.`);
    expect(screen.getByRole("link", { name: "Aller à la dernière page" })).toHaveAttribute(
      "href",
      "/admin/journal?action=compte_valide&page=3",
    );
  });
  test("filtre ignoré : insécable avant « : »", () => {
    const { container } = render(<FiltreIgnore />);
    expect(container.textContent).toContain(`n'existe pas${NBSP}: ce filtre a été ignoré.`);
  });
});
