import { describe, expect, test } from "vitest";
import { MESSAGE_DONNEES_INVALIDES } from "./erreurs";
import { messageApi } from "./messages";

describe("messageApi", () => {
  test("reprend le detail texte de l'API tel quel", () => {
    expect(messageApi({ detail: "Le mot de passe actuel est incorrect." })).toBe("Le mot de passe actuel est incorrect.");
  });
  test("422 : premier message, sans préfixe technique, avec majuscule et point", () => {
    expect(messageApi({ detail: [{ msg: "Value error, la note contient des caractères de contrôle" }] })).toBe(
      "La note contient des caractères de contrôle.",
    );
  });
  test("422 : un message qui finit déjà par un point n'en reçoit pas un second", () => {
    expect(messageApi({ detail: [{ msg: "Trop long." }] })).toBe("Trop long.");
  });
  test("liste sans message, détail vide ou absent : texte générique", () => {
    expect(messageApi({ detail: [{}] })).toBe(MESSAGE_DONNEES_INVALIDES);
    expect(messageApi({ detail: "  " })).toBe(MESSAGE_DONNEES_INVALIDES);
    expect(messageApi(undefined)).toBe(MESSAGE_DONNEES_INVALIDES);
    expect(messageApi(null)).toBe(MESSAGE_DONNEES_INVALIDES);
  });
});
