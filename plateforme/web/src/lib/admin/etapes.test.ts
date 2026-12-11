import { describe, expect, test } from "vitest";
import { MESSAGE_ACQUITTEMENT, MESSAGE_SERVEUR, messageReponse, peutPublier, resumeEtapes, type EtapeSortie, type PublicationDetail } from "./etapes";

const NBSP = " ";

const LIBELLES: Record<string, string> = {
  telechargement: "Télécharger les données du PAM",
  nettoyage: "Nettoyer",
  controles: "Contrôler la qualité",
  calcul: "Calculer les prévisions",
  relecture: "Relecture par l'administrateur",
  publication: "Publication",
};
const STATUTS: Record<string, string> = { a_faire: "À faire", en_cours: "En cours", ok: "Terminée", echec: "Échec", ignoree: "Ignorée" };

/** Six étapes dans l'ordre de l'API, avec les statuts donnés (les suivantes à faire). */
function etapes(...statuts: string[]): EtapeSortie[] {
  return Object.keys(LIBELLES).map((code, i) => {
    const statut = statuts[i] ?? "a_faire";
    return {
      code,
      libelle: LIBELLES[code],
      statut,
      statut_libelle: STATUTS[statut],
      message: statut === "echec" ? `Fichier illisible${NBSP}: colonnes manquantes.` : null,
      debut: null,
      fin: null,
    };
  });
}

function detail(surcharge: Partial<PublicationDetail> = {}, statut = "brouillon"): PublicationDetail {
  return {
    publication: {
      id: 12,
      statut,
      statut_libelle: statut === "brouillon" ? "Brouillon" : "Publiée",
      source: "calcul",
      source_libelle: "Calcul",
      methode: "modele",
      methode_libelle: "Modèle",
      mois_origine: "2026-11",
      cree_le: "2026-12-11T10:00:00Z",
      publiee_le: null,
      abandonnee_le: null,
      auteur_libelle: "Admin (admin@essai.local)",
      publiee_par_libelle: null,
      version_modele: "v1.0",
      commit: "0123456789abcdef",
      empreinte_modele: "a".repeat(64),
      empreinte_donnees: "b".repeat(64),
      travail_id: 3,
    },
    travail: null,
    rapport: null,
    apercu_h3: [],
    apercu_h4: [],
    publiable: true,
    motif_non_publiable: null,
    acquittement_requis: false,
    ...surcharge,
  };
}

describe("resumeEtapes", () => {
  test("étape courante et nombre d'étapes terminées", () => {
    const r = resumeEtapes(etapes("ok", "ok", "en_cours"));
    expect(r).toEqual({ courante: "controles", terminees: 2, echec: null, fini: false });
  });

  test("avant le démarrage : aucune étape courante, rien de fini", () => {
    expect(resumeEtapes(etapes())).toEqual({ courante: null, terminees: 0, echec: null, fini: false });
  });

  test("échec : l'étape en échec est renvoyée et le suivi est fini", () => {
    const r = resumeEtapes(etapes("ok", "echec"));
    expect(r.echec?.code).toBe("nettoyage");
    expect(r.echec?.message).toBe(`Fichier illisible${NBSP}: colonnes manquantes.`);
    expect(r.courante).toBeNull();
    expect(r.fini).toBe(true);
  });

  test("brouillon en attente de relecture : la relecture est l'étape courante, pas encore fini", () => {
    const r = resumeEtapes(etapes("ok", "ok", "ok", "ok", "en_cours"));
    expect(r).toEqual({ courante: "relecture", terminees: 4, echec: null, fini: false });
  });

  test("fin : publication faite (ou abandonnée, étape ignorée)", () => {
    expect(resumeEtapes(etapes("ok", "ok", "ok", "ok", "ok", "ok"))).toEqual({ courante: null, terminees: 6, echec: null, fini: true });
    expect(resumeEtapes(etapes("ok", "ok", "ok", "ok", "ok", "ignoree")).fini).toBe(true);
  });

  test("liste vide : rien de fini", () => {
    expect(resumeEtapes([])).toEqual({ courante: null, terminees: 0, echec: null, fini: false });
  });
});

describe("peutPublier", () => {
  test("bloquant : impossible, avec la raison de l'API", () => {
    const motif = `Un contrôle bloquant interdit la publication${NBSP}: aucun mois plus récent.`;
    expect(peutPublier(detail({ publiable: false, motif_non_publiable: motif }), true)).toEqual({ possible: false, raison: motif });
  });

  test("à examiner sans la case cochée : impossible", () => {
    const r = peutPublier(detail({ acquittement_requis: true }), false);
    expect(r.possible).toBe(false);
    expect(r.raison).toBe(MESSAGE_ACQUITTEMENT);
  });

  test("à examiner avec la case cochée : possible", () => {
    expect(peutPublier(detail({ acquittement_requis: true }), true)).toEqual({ possible: true, raison: null });
  });

  test("tout conforme : possible sans case", () => {
    expect(peutPublier(detail(), false)).toEqual({ possible: true, raison: null });
  });

  test("publication déjà publiée : impossible, raison de l'API", () => {
    const r = peutPublier(detail({ publiable: false, motif_non_publiable: "Cette publication n'est pas un brouillon." }, "publiee"), true);
    expect(r).toEqual({ possible: false, raison: "Cette publication n'est pas un brouillon." });
  });

  test("statut autre que brouillon sans motif de l'API : impossible quand même", () => {
    const r = peutPublier(detail({ publiable: true }, "publiee"), true);
    expect(r.possible).toBe(false);
    expect(r.raison).toBeTruthy();
  });
});

describe("messageReponse", () => {
  test("erreur du serveur (5xx) : message générique, jamais « informations non valides »", () => {
    expect(messageReponse(500, "Internal Server Error")).toBe(MESSAGE_SERVEUR);
    expect(messageReponse(502, undefined)).toBe(MESSAGE_SERVEUR);
  });

  test("refus de l'API : son message tel quel", () => {
    expect(messageReponse(409, { detail: "Une préparation est déjà en cours." })).toBe("Une préparation est déjà en cours.");
    expect(messageReponse(413, { detail: "Fichier trop volumineux (50 Mo au plus)." })).toBe("Fichier trop volumineux (50 Mo au plus).");
  });
});
