import { render } from "@testing-library/react";
import { describe, expect, test } from "vitest";
import Confidentialite from "./page";

describe("page de confidentialité", () => {
  test("décrit le suivi de marchés, la préférence, le journal d'envoi et le désabonnement", () => {
    render(<Confidentialite />);
    const texte = document.body.textContent ?? "";
    expect(texte).toContain("Les marchés que vous suivez");
    expect(texte).toContain("désactivée par défaut");
    expect(texte).toContain("Le contenu du courriel n'est jamais conservé");
    expect(texte).toContain("empreinte (SHA-256)");
    expect(texte).toContain("Ne plus recevoir ces courriels");
    expect(texte).toMatch(/Journal d'envoi des courriels de publication : 12 mois au plus/);
  });

  test("refus : suppression lors de la première purge qui suit les 30 jours", () => {
    render(<Confidentialite />);
    const texte = (document.body.textContent ?? "").replace(/\s+/g, " ");
    expect(texte).toContain("lors de la première purge qui suit ces 30 jours");
    expect(texte).not.toContain("dès que le refus date");
  });
});
