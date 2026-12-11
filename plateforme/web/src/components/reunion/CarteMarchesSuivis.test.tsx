import { render, screen } from "@testing-library/react";
import { describe, expect, test } from "vitest";
import type { components } from "@/lib/api/types";
import { CarteMarchesSuivis } from "./CarteMarchesSuivis";

type Ligne = components["schemas"]["LignePrevision"];

function ligne(market_id: number, alerte: boolean, cereale = "mil"): Ligne {
  return {
    alerte,
    borne_basse: 90,
    borne_haute: 110,
    cereale,
    cereale_libelle: cereale,
    dernier_prix: 100,
    horizon: 3,
    libelle_reference: "naïve corrigée",
    market_id,
    marche: `Marché ${market_id}`,
    mois_cible: "2026-12",
    mois_origine: "2026-09",
    motif_absence: null,
    prevision: 100,
    qualite: { figees_24m: 0, manquants_24m: 0, suspects_24m: 0 },
    reference: 99,
    region: "Nord",
    region_libelle: "Nord",
    selectionnee: false,
    variation_pct: alerte ? 12 : 1,
  };
}

const LIGNES = [ligne(1, true), ligne(1, true, "sorgho"), ligne(2, false), ligne(3, true)];

describe("carte « Vos marchés suivis »", () => {
  test("marchés suivis : nombre de risques de hausse de la réunion et lien vers la liste filtrée", () => {
    render(
      <CarteMarchesSuivis lignes={LIGNES} suivis={[1, 2]} notifications hrefListe="/marches?suivis=1&reunion=2026-12" />,
    );
    expect(screen.getByRole("heading", { name: "Vos marchés suivis" })).toBeInTheDocument();
    expect(screen.getByText("2 risques de hausse sur vos 2 marchés suivis.")).toBeInTheDocument();
    expect(screen.getByRole("link", { name: /Voir vos marchés suivis dans la liste/ })).toHaveAttribute(
      "href",
      "/marches?suivis=1&reunion=2026-12",
    );
    // Préférence vraie : pas d'invitation au courriel.
    expect(screen.queryByRole("link", { name: "Recevoir un courriel à chaque publication" })).not.toBeInTheDocument();
  });

  test("aucun marché suivi : invitation à suivre depuis la fiche, pas de lien vers la liste filtrée", () => {
    render(<CarteMarchesSuivis lignes={LIGNES} suivis={[]} notifications hrefListe="/marches?suivis=1" />);
    expect(screen.getByText("Suivez des marchés depuis leur fiche pour les retrouver ici.")).toBeInTheDocument();
    expect(screen.queryByRole("link", { name: /Voir vos marchés suivis/ })).not.toBeInTheDocument();
  });

  test("préférence fausse : lien « Recevoir un courriel à chaque publication » vers /compte#notifications", () => {
    render(<CarteMarchesSuivis lignes={LIGNES} suivis={[3]} notifications={false} hrefListe="/marches?suivis=1" />);
    expect(screen.getByText("1 risque de hausse sur votre marché suivi.")).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Recevoir un courriel à chaque publication" })).toHaveAttribute(
      "href",
      "/compte#notifications",
    );
  });
});
