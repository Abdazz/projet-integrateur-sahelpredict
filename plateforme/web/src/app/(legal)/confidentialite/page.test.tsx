import { render } from "@testing-library/react";
import { describe, expect, test } from "vitest";
import Confidentialite from "./page";

describe("page de confidentialité", () => {
  test("décrit le suivi de marchés, la préférence, le journal d'envoi et le désabonnement", () => {
    render(<Confidentialite />);
    const texte = document.body.textContent ?? "";
    expect(texte).toContain("Les marchés que vous suivez");
    expect(texte).toContain("désactivée par défaut");
    expect(texte.replace(/[ \n]+/g, " ")).toContain(
      "La date de son activation est conservée comme preuve de votre consentement\u00a0; elle est effacée dès que vous la désactivez ou que vous vous désabonnez.",
    );
    expect(texte).toContain("Le contenu du courriel n'est jamais conservé");
    expect(texte).toContain("empreinte (SHA-256)");
    expect(texte).toContain(
      "depuis la page «\u00a0Mon compte\u00a0» (section «\u00a0Notifications et marchés suivis\u00a0») ou par le lien présent dans chaque courriel.",
    );
    expect(texte).not.toContain("depuis cette page");
    expect(texte).toMatch(/Journal d'envoi des courriels de publication : 12 mois au plus/);
  });

  test("refus : suppression lors de la première purge qui suit les 30 jours", () => {
    render(<Confidentialite />);
    const texte = (document.body.textContent ?? "").replace(/\s+/g, " ");
    expect(texte).toContain("lors de la première purge qui suit ces 30 jours");
    expect(texte).not.toContain("dès que le refus date");
  });
});
