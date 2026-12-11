import { describe, expect, test } from "vitest";
import { MESSAGE_DONNEES_INVALIDES } from "./erreurs";
import { MESSAGE_SERVEUR, messageApi, messageReponse } from "./messages";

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

describe("messageReponse", () => {
  test("erreur du serveur (5xx) : message générique, jamais « informations non valides »", () => {
    expect(messageReponse(500, "Internal Server Error")).toBe(MESSAGE_SERVEUR);
    expect(messageReponse(502, undefined)).toBe(MESSAGE_SERVEUR);
    expect(MESSAGE_SERVEUR).toBe("Erreur du serveur\u00a0: l'opération n'a pas abouti. Réessayez dans un instant.");
  });

  test("refus de l'API (4xx) : même message que messageApi", () => {
    expect(messageReponse(409, { detail: "Une préparation est déjà en cours." })).toBe("Une préparation est déjà en cours.");
    expect(messageReponse(422, { detail: [{ msg: "Value error, trop long" }] })).toBe("Trop long.");
    expect(messageReponse(400, undefined)).toBe(MESSAGE_DONNEES_INVALIDES);
  });
});
