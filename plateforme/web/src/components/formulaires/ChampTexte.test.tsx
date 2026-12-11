import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, test } from "vitest";
import { ChampMotDePasse, ChampTexte } from "./ChampTexte";
import { MessageErreur } from "./MessageErreur";

describe("ChampTexte", () => {
  test("affiche son libellé relié au champ", () => {
    render(<ChampTexte label="Courriel professionnel" name="courriel" />);
    expect(screen.getByLabelText("Courriel professionnel")).toBeInTheDocument();
  });

  test("relie l'erreur par aria-describedby et marque le champ invalide", () => {
    render(<ChampTexte label="Courriel" name="courriel" erreur="Saisissez une adresse valide." />);
    const champ = screen.getByLabelText("Courriel");
    expect(champ).toHaveAttribute("aria-invalid", "true");
    const erreur = screen.getByText("Saisissez une adresse valide.");
    expect(champ.getAttribute("aria-describedby")).toContain(erreur.id);
  });

  test("sans erreur, le champ n'est pas marqué invalide", () => {
    render(<ChampTexte label="Courriel" name="courriel" />);
    expect(screen.getByLabelText("Courriel")).not.toHaveAttribute("aria-invalid", "true");
  });

  test("relie aussi l'aide au champ", () => {
    render(<ChampTexte label="Mot de passe" name="mdp" aide="12 caractères au minimum." />);
    const champ = screen.getByLabelText("Mot de passe");
    expect(champ.getAttribute("aria-describedby")).toContain(
      screen.getByText("12 caractères au minimum.").id,
    );
  });
});

describe("ChampMotDePasse", () => {
  test("le bouton Afficher bascule la visibilité", async () => {
    render(<ChampMotDePasse label="Mot de passe" name="mdp" />);
    const champ = screen.getByLabelText("Mot de passe");
    expect(champ).toHaveAttribute("type", "password");
    await userEvent.click(screen.getByRole("button", { name: /afficher/i }));
    expect(champ).toHaveAttribute("type", "text");
    await userEvent.click(screen.getByRole("button", { name: /masquer/i }));
    expect(champ).toHaveAttribute("type", "password");
  });
});

describe("MessageErreur", () => {
  test("annonce le message dans une zone role=alert", () => {
    render(<MessageErreur>Courriel ou mot de passe incorrect.</MessageErreur>);
    expect(screen.getByRole("alert")).toHaveTextContent("Courriel ou mot de passe incorrect.");
  });
  test("n'affiche rien sans message", () => {
    const { container } = render(<MessageErreur>{null}</MessageErreur>);
    expect(container).toBeEmptyDOMElement();
  });
});
