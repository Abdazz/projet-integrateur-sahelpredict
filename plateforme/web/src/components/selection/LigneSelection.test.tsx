import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, test, vi } from "vitest";
import { LigneSelection } from "./LigneSelection";

function monter(surEnregistrer = vi.fn().mockResolvedValue(undefined), noteInitiale = "") {
  const surRetirer = vi.fn();
  render(
    <LigneSelection
      marche="Boromo"
      regionLibelle="Boucle Du Mouhoun"
      cereale="mil"
      ligne={null}
      noteInitiale={noteInitiale}
      enregistrer={surEnregistrer}
      onRetirer={surRetirer}
    />,
  );
  return { surEnregistrer, surRetirer, champ: screen.getByLabelText(/Note pour Boromo/) };
}

describe("LigneSelection", () => {
  test("enregistre la note à la sortie du champ puis affiche « Enregistré »", async () => {
    const { surEnregistrer, champ } = monter();
    await userEvent.type(champ, "Vérifier auprès du terrain");
    expect(surEnregistrer).not.toHaveBeenCalled();
    await userEvent.tab();
    expect(surEnregistrer).toHaveBeenCalledWith("Vérifier auprès du terrain");
    expect(await screen.findByText("Enregistré")).toBeInTheDocument();
  });

  test("n'enregistre pas une note inchangée", async () => {
    const { surEnregistrer, champ } = monter(undefined, "Déjà là");
    await userEvent.click(champ);
    await userEvent.tab();
    expect(surEnregistrer).not.toHaveBeenCalled();
  });

  test("affiche un compteur et refuse plus de 500 caractères", async () => {
    const { surEnregistrer, champ } = monter();
    expect(screen.getByText(/0\s*\/\s*500/)).toBeInTheDocument();
    await userEvent.click(champ);
    await userEvent.paste("a".repeat(501));
    expect(screen.getByText(/501\s*\/\s*500/)).toBeInTheDocument();
    await userEvent.tab();
    expect(surEnregistrer).not.toHaveBeenCalled();
    expect(champ).toHaveAttribute("aria-invalid", "true");
    expect(screen.getByText(/au plus 500 caractères/)).toBeInTheDocument();
  });

  test("garde le texte saisi et signale l'échec", async () => {
    const echec = vi.fn().mockRejectedValue(new Error("La note n'a pas pu être enregistrée."));
    const { champ } = monter(echec);
    await userEvent.type(champ, "Ma note");
    await userEvent.tab();
    await waitFor(() => expect(screen.getByRole("alert")).toHaveTextContent("La note n'a pas pu être enregistrée."));
    expect(champ).toHaveValue("Ma note");
  });

  test("le bouton Retirer nomme le marché et la céréale", async () => {
    const { surRetirer } = monter();
    await userEvent.click(screen.getByRole("button", { name: "Retirer Boromo, mil, de ma sélection" }));
    expect(surRetirer).toHaveBeenCalled();
  });
});
