import { act, fireEvent, render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, test, vi } from "vitest";
import type { components } from "@/lib/api/types";

const get = vi.fn();
const post = vi.fn();
const refresh = vi.fn();
vi.mock("@/lib/api/client", () => ({
  apiClient: {
    GET: (...a: unknown[]) => get(...a),
    POST: (...a: unknown[]) => post(...a),
    PUT: vi.fn(),
    DELETE: vi.fn(),
  },
}));
vi.mock("next/navigation", () => ({
  useRouter: () => ({ refresh }),
  useSearchParams: () => new URLSearchParams(""),
}));

import { ActionsPublication, TEXTE_PUBLIER } from "./ActionsPublication";
import { ApercuPrevisions, MENTION_APERCU } from "./ApercuPrevisions";
import { FormulairePreparation } from "./FormulairePreparation";
import { RapportQualite } from "./RapportQualite";
import { SuiviEtapes } from "./SuiviEtapes";

type Travail = components["schemas"]["TravailSortie"];
type Etape = components["schemas"]["EtapeSortie"];
type Detail = components["schemas"]["PublicationDetail"];
type Ligne = components["schemas"]["LignePrevision"];
type Rapport = components["schemas"]["RapportQualite"];

const NBSP = " ";
/** jest-dom et Testing Library ramènent les espaces (U+00A0 compris) à une espace ordinaire : on compare ainsi. */
const plat = (s: string) => s.replace(/\u00a0/g, " ");
const CODES = ["telechargement", "nettoyage", "controles", "calcul", "relecture", "publication"];
const LIBELLES = [
  "Télécharger les données du PAM",
  "Nettoyer",
  "Contrôler la qualité",
  "Calculer les prévisions",
  "Relecture par l'administrateur",
  "Publication",
];
const STATUTS: Record<string, string> = { a_faire: "À faire", en_cours: "En cours", ok: "Terminée", echec: "Échec", ignoree: "Ignorée" };

function etapes(...statuts: string[]): Etape[] {
  return CODES.map((code, i) => {
    const statut = statuts[i] ?? "a_faire";
    return { code, libelle: LIBELLES[i], statut, statut_libelle: STATUTS[statut], message: null, debut: null, fin: null };
  });
}

function travail(surcharge: Partial<Travail> = {}): Travail {
  return {
    id: 5,
    statut: "en_cours",
    statut_libelle: "En cours",
    interrompu: false,
    source: "fichier",
    source_libelle: "Fichier déposé",
    debut: "2026-12-11T10:00:00Z",
    fin: null,
    cree_par_libelle: "Admin (admin@essai.local)",
    publication_id: null,
    etapes: etapes("ok", "en_cours"),
    ...surcharge,
  };
}

const ok = (data: unknown, status = 200) => ({ data, error: undefined, response: { ok: true, status } });
const ko = (detail: unknown, status: number) => ({ data: undefined, error: { detail }, response: { ok: false, status } });

function ligne(partiel: Partial<Ligne> = {}): Ligne {
  return {
    alerte: false,
    borne_basse: 240,
    borne_haute: 300,
    cereale: "mil",
    cereale_libelle: "mil",
    dernier_prix: 260,
    horizon: 3,
    libelle_reference: "naïve corrigée",
    market_id: 1,
    marche: "Kaya",
    mois_cible: "2027-02",
    mois_origine: "2026-11",
    motif_absence: null,
    prevision: 270,
    qualite: { figees_24m: 0, manquants_24m: 0, suspects_24m: 0 },
    reference: 265,
    region: "Centre-Nord",
    region_libelle: "Centre-Nord",
    selectionnee: false,
    variation_pct: 3.8,
    ...partiel,
  };
}

function detail(surcharge: Partial<Detail> = {}): Detail {
  return {
    publication: {
      id: 12,
      statut: "brouillon",
      statut_libelle: "Brouillon",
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
      travail_id: 5,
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

beforeEach(() => {
  for (const f of [get, post, refresh]) f.mockReset();
});

afterEach(() => {
  vi.useRealTimers();
});

/** Laisse s'écouler `ms` millisecondes simulées et résoudre les promesses en attente. */
async function avancer(ms: number) {
  await act(async () => {
    await vi.advanceTimersByTimeAsync(ms);
  });
}

describe("SuiviEtapes", () => {
  test("sonde toutes les 2 000 ms tant que le travail est en cours, puis s'arrête et propose la relecture", async () => {
    vi.useFakeTimers();
    get
      .mockResolvedValueOnce(ok(travail()))
      .mockResolvedValueOnce(ok(travail({ statut: "termine", statut_libelle: "Terminé", publication_id: 12, etapes: etapes("ok", "ok", "ok", "ok", "en_cours") })));
    const onFin = vi.fn();
    render(<SuiviEtapes travailId={5} onFin={onFin} />);
    await avancer(0);
    expect(get).toHaveBeenCalledTimes(1);
    expect(get).toHaveBeenCalledWith("/api/v1/admin/travaux/{travail_id}", { params: { path: { travail_id: 5 } } });
    expect(screen.getByText("Nettoyer").closest("li")).toHaveTextContent("En cours");

    await avancer(1999);
    expect(get).toHaveBeenCalledTimes(1);
    await avancer(1);
    expect(get).toHaveBeenCalledTimes(2);

    await avancer(10_000);
    expect(get).toHaveBeenCalledTimes(2);
    const lien = screen.getByRole("link", { name: "Relire la publication" });
    expect(lien).toHaveAttribute("href", "/admin/publications/12");
    expect(onFin).toHaveBeenCalledTimes(1);
  });

  test("les six étapes sont listées dans l'ordre, dans une zone annoncée poliment", async () => {
    vi.useFakeTimers();
    get.mockResolvedValue(ok(travail()));
    render(<SuiviEtapes travailId={5} />);
    await avancer(0);
    const liste = screen.getByRole("list", { name: /Étapes de la préparation/ });
    expect(within(liste).getAllByRole("listitem").map((li) => li.querySelector("[data-libelle]")?.textContent)).toEqual(LIBELLES);
    expect(liste.closest("[aria-live]")).toHaveAttribute("aria-live", "polite");
  });

  test("échec : message de l'étape en role=alert, plus de sondage", async () => {
    vi.useFakeTimers();
    const e = etapes("ok", "echec");
    e[1].message = `Fichier illisible${NBSP}: colonnes manquantes.`;
    get.mockResolvedValue(ok(travail({ statut: "echec", statut_libelle: "Échec", etapes: e })));
    render(<SuiviEtapes travailId={5} />);
    await avancer(0);
    expect(screen.getByRole("alert")).toHaveTextContent(plat(`Fichier illisible${NBSP}: colonnes manquantes.`));
    await avancer(6000);
    expect(get).toHaveBeenCalledTimes(1);
    expect(screen.queryByRole("link", { name: "Relire la publication" })).toBeNull();
  });

  test("travail interrompu : arrêt du sondage, explication et nouvelle préparation possible", async () => {
    vi.useFakeTimers();
    const e = etapes("ok", "echec");
    e[1].message = `Préparation interrompue${NBSP}: le processus s'est arrêté.`;
    get.mockResolvedValue(ok(travail({ statut: "echec", statut_libelle: "Échec", interrompu: true, etapes: e })));
    render(<SuiviEtapes travailId={5} />);
    await avancer(0);
    const alerte = screen.getByRole("alert");
    expect(alerte).toHaveTextContent("Préparation interrompue");
    expect(alerte).toHaveTextContent("Vous pouvez lancer une nouvelle préparation.");
    await avancer(6000);
    expect(get).toHaveBeenCalledTimes(1);
  });

  test("réponse d'erreur de l'API : message affiché tel quel, sondage arrêté", async () => {
    vi.useFakeTimers();
    get.mockResolvedValue(ko("Travail inconnu", 404));
    render(<SuiviEtapes travailId={99} />);
    await avancer(0);
    expect(screen.getByRole("alert")).toHaveTextContent("Travail inconnu");
    await avancer(6000);
    expect(get).toHaveBeenCalledTimes(1);
  });

  test("démontage : plus aucun sondage", async () => {
    vi.useFakeTimers();
    get.mockResolvedValue(ok(travail()));
    const { unmount } = render(<SuiviEtapes travailId={5} />);
    await avancer(0);
    expect(get).toHaveBeenCalledTimes(1);
    unmount();
    await avancer(10_000);
    expect(get).toHaveBeenCalledTimes(1);
  });

  test("un nouveau rendu n'empile pas les sondages", async () => {
    vi.useFakeTimers();
    get.mockResolvedValue(ok(travail()));
    const { rerender } = render(<SuiviEtapes travailId={5} onFin={() => {}} />);
    await avancer(0);
    rerender(<SuiviEtapes travailId={5} onFin={() => {}} />);
    rerender(<SuiviEtapes travailId={5} onFin={() => {}} />);
    await avancer(2000);
    expect(get).toHaveBeenCalledTimes(2);
    await avancer(2000);
    expect(get).toHaveBeenCalledTimes(3);
  });

  test("figé : un travail terminé fourni n'est jamais sondé", async () => {
    vi.useFakeTimers();
    render(<SuiviEtapes travailId={5} initial={travail({ statut: "termine", statut_libelle: "Terminé", publication_id: 12, etapes: etapes("ok", "ok", "ok", "ok", "en_cours") })} fige />);
    await avancer(10_000);
    expect(get).not.toHaveBeenCalled();
    expect(screen.getByText("Relecture par l'administrateur").closest("li")).toHaveTextContent("En cours");
    // Sur la page de la publication elle-même, pas de lien vers elle.
    expect(screen.queryByRole("link", { name: "Relire la publication" })).toBeNull();
  });
  test("travail fourni déjà fini (non figé) : aucune lecture", async () => {
    vi.useFakeTimers();
    const e = etapes("ok", "echec");
    render(<SuiviEtapes travailId={5} initial={travail({ statut: "echec", statut_libelle: "Échec", interrompu: true, etapes: e })} />);
    await avancer(6000);
    expect(get).not.toHaveBeenCalled();
    expect(screen.getByRole("alert")).toHaveTextContent("Préparation interrompue");
  });

  test("travail fourni en cours : sondage immédiat", async () => {
    vi.useFakeTimers();
    get.mockResolvedValue(ok(travail()));
    render(<SuiviEtapes travailId={5} initial={travail()} />);
    await avancer(0);
    expect(get).toHaveBeenCalledTimes(1);
  });

  test("figé : suit le travail fourni par la page après un rafraîchissement (publication abandonnée)", () => {
    const avant = travail({ statut: "termine", statut_libelle: "Terminé", publication_id: 12, etapes: etapes("ok", "ok", "ok", "ok", "en_cours") });
    const { rerender } = render(<SuiviEtapes travailId={5} initial={avant} fige />);
    rerender(<SuiviEtapes travailId={5} initial={{ ...avant, etapes: etapes("ok", "ok", "ok", "ok", "ok", "ignoree") }} fige />);
    expect(screen.getByText("Publication").closest("li")).toHaveTextContent("Ignorée");
    expect(get).not.toHaveBeenCalled();
  });
});

describe("FormulairePreparation", () => {
  test("libellé du champ, type CSV et bouton de lancement", () => {
    render(<FormulairePreparation onLance={() => {}} />);
    const champ = screen.getByLabelText(/Fichier du PAM \(facultatif\)/);
    expect(champ).toHaveAttribute("type", "file");
    expect(champ.getAttribute("accept")).toContain(".csv");
    expect(screen.getByText(/sans fichier, les données sont téléchargées depuis HDX/)).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Lancer la préparation" })).toBeEnabled();
  });

  test("fichier de plus de 50 Mo refusé avant l'envoi, avec le message de l'API", async () => {
    render(<FormulairePreparation onLance={() => {}} />);
    const gros = new File(["x"], "pam.csv", { type: "text/csv" });
    Object.defineProperty(gros, "size", { value: 50 * 1024 * 1024 + 1 });
    fireEvent.change(screen.getByLabelText(/Fichier du PAM/), { target: { files: [gros] } });
    await userEvent.click(screen.getByRole("button", { name: "Lancer la préparation" }));
    expect(post).not.toHaveBeenCalled();
    expect(screen.getByRole("alert")).toHaveTextContent("Fichier trop volumineux (50 Mo au plus).");
  });

  test("envoie le fichier en multipart (champ « fichier ») et remonte le travail créé", async () => {
    post.mockResolvedValue(ok(travail(), 202));
    const onLance = vi.fn();
    render(<FormulairePreparation onLance={onLance} />);
    const f = new File(["date,market_id\n"], "pam.csv", { type: "text/csv" });
    await userEvent.upload(screen.getByLabelText(/Fichier du PAM/), f);
    await userEvent.click(screen.getByRole("button", { name: "Lancer la préparation" }));
    expect(post).toHaveBeenCalledTimes(1);
    const [chemin, options] = post.mock.calls[0] as [string, { bodySerializer: () => FormData }];
    expect(chemin).toBe("/api/v1/admin/publications/preparations");
    const corps = options.bodySerializer();
    expect(corps).toBeInstanceOf(FormData);
    expect((corps.get("fichier") as File).name).toBe("pam.csv");
    expect(onLance).toHaveBeenCalledWith(expect.objectContaining({ id: 5 }));
  });

  test("sans fichier : aucun champ « fichier » (téléchargement depuis HDX)", async () => {
    post.mockResolvedValue(ok(travail({ source: "hdx", source_libelle: "Téléchargement depuis HDX" }), 202));
    render(<FormulairePreparation onLance={() => {}} />);
    await userEvent.click(screen.getByRole("button", { name: "Lancer la préparation" }));
    const [, options] = post.mock.calls[0] as [string, { bodySerializer: () => FormData }];
    expect(options.bodySerializer().has("fichier")).toBe(false);
  });

  test("refus de l'API (409) affiché tel quel", async () => {
    const msg = `Un brouillon attend déjà sa relecture${NBSP}: publiez-le ou abandonnez-le.`;
    post.mockResolvedValue(ko(msg, 409));
    const onLance = vi.fn();
    render(<FormulairePreparation onLance={onLance} />);
    await userEvent.click(screen.getByRole("button", { name: "Lancer la préparation" }));
    expect(screen.getByRole("alert")).toHaveTextContent(plat(msg));
    expect(onLance).not.toHaveBeenCalled();
  });
});

describe("ActionsPublication", () => {
  test("acquittement requis : « Publier » désactivé tant que la case n'est pas cochée", async () => {
    render(<ActionsPublication detail={detail({ acquittement_requis: true })} />);
    const publier = screen.getByRole("button", { name: "Publier" });
    expect(publier).toBeDisabled();
    await userEvent.click(screen.getByRole("checkbox", { name: "J'ai pris connaissance des contrôles à examiner" }));
    expect(publier).toBeEnabled();
  });

  test("sans contrôle à examiner : pas de case, « Publier » actif", () => {
    render(<ActionsPublication detail={detail()} />);
    expect(screen.queryByRole("checkbox")).toBeNull();
    expect(screen.getByRole("button", { name: "Publier" })).toBeEnabled();
  });

  test("bloquant : « Publier » désactivé avec la raison de l'API, « Abandonner » possible", () => {
    const motif = "Un contrôle bloquant interdit la publication.";
    render(<ActionsPublication detail={detail({ publiable: false, motif_non_publiable: motif })} />);
    expect(screen.getByRole("button", { name: "Publier" })).toBeDisabled();
    expect(screen.getByText(motif)).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Abandonner" })).toBeEnabled();
  });

  test("boutons absents si la publication n'est pas un brouillon", () => {
    const d = detail({ publiable: false, motif_non_publiable: "Cette publication n'est pas un brouillon." });
    d.publication = { ...d.publication, statut: "publiee", statut_libelle: "Publiée" };
    render(<ActionsPublication detail={d} />);
    expect(screen.queryByRole("button", { name: "Publier" })).toBeNull();
    expect(screen.queryByRole("button", { name: "Abandonner" })).toBeNull();
  });

  test("« Publier » demande confirmation, envoie l'acquittement, rafraîchit et annonce le résultat", async () => {
    post.mockResolvedValue(ok({ ...detail().publication, statut: "publiee", statut_libelle: "Publiée" }));
    render(<ActionsPublication detail={detail({ acquittement_requis: true })} />);
    await userEvent.click(screen.getByRole("checkbox", { name: "J'ai pris connaissance des contrôles à examiner" }));
    await userEvent.click(screen.getByRole("button", { name: "Publier" }));
    const boite = screen.getByRole("dialog");
    expect(TEXTE_PUBLIER).toBe(
      `Publier rend ces prévisions visibles par tous les utilisateurs et charge les nouveaux prix${NBSP}; une publication ne peut plus être modifiée.`,
    );
    expect(boite).toHaveTextContent(plat(TEXTE_PUBLIER));
    expect(post).not.toHaveBeenCalled();
    await userEvent.click(within(boite).getByRole("button", { name: "Confirmer la publication" }));
    expect(post).toHaveBeenCalledWith("/api/v1/admin/publications/{publication_id}/publier", {
      params: { path: { publication_id: 12 } },
      body: { acquittement: true },
    });
    expect(refresh).toHaveBeenCalled();
    expect(await screen.findByRole("status")).toHaveTextContent("publiée");
  });

  test("refus de l'API (409) affiché tel quel dans la confirmation, rafraîchissement seulement à la fermeture", async () => {
    const msg = `Une publication plus récente existe déjà${NBSP}: préparez-en une nouvelle.`;
    post.mockResolvedValue(ko(msg, 409));
    render(<ActionsPublication detail={detail()} />);
    await userEvent.click(screen.getByRole("button", { name: "Publier" }));
    const boite = screen.getByRole("dialog");
    await userEvent.click(within(boite).getByRole("button", { name: "Confirmer la publication" }));
    expect(within(boite).getByRole("alert")).toHaveTextContent(plat(msg));
    // La boîte reste ouverte avec le message : la page n'est pas rafraîchie sous elle.
    expect(refresh).not.toHaveBeenCalled();
    await userEvent.click(within(boite).getByRole("button", { name: "Annuler" }));
    expect(refresh).toHaveBeenCalledTimes(1);
  });

  test("fermeture sans tentative : aucun rafraîchissement", async () => {
    render(<ActionsPublication detail={detail()} />);
    await userEvent.click(screen.getByRole("button", { name: "Abandonner" }));
    await userEvent.click(within(screen.getByRole("dialog")).getByRole("button", { name: "Annuler" }));
    expect(refresh).not.toHaveBeenCalled();
  });

  test("« Abandonner » demande confirmation puis appelle l'API", async () => {
    post.mockResolvedValue(ok({ ...detail().publication, statut: "abandonnee", statut_libelle: "Abandonnée" }));
    render(<ActionsPublication detail={detail()} />);
    await userEvent.click(screen.getByRole("button", { name: "Abandonner" }));
    const boite = screen.getByRole("dialog");
    await userEvent.click(within(boite).getByRole("button", { name: "Confirmer l'abandon" }));
    expect(post).toHaveBeenCalledWith("/api/v1/admin/publications/{publication_id}/abandonner", {
      params: { path: { publication_id: 12 } },
    });
    expect(refresh).toHaveBeenCalled();
    expect(await screen.findByRole("status")).toHaveTextContent("abandonnée");
  });
});

describe("RapportQualite", () => {
  const rapport: Rapport = {
    niveau: "attention",
    niveau_libelle: "À examiner",
    controles: [
      { code: "nouveau_mois", libelle: "Nouveau mois de données", niveau: "ok", niveau_libelle: "Conforme", message: "Mois 2026-11 nouveau.", details: [] },
      {
        code: "revisions",
        libelle: "Prix révisés",
        niveau: "attention",
        niveau_libelle: "À examiner",
        message: `1 prix déjà chargé(s) révisé(s)${NBSP}: à examiner.`,
        details: [{ market_id: 1, marche: "Kaya", cereale: "mil", mois: "2026-10", ancien: 250, nouveau: 262.5 }],
      },
    ],
  };

  test("niveau global puis un bloc par contrôle, détails repliables en tableau", () => {
    render(<RapportQualite rapport={rapport} cereales={{ mil: "mil (libellé API)" }} />);
    expect(screen.getByText("Niveau global", { exact: false }).closest("p")).toHaveTextContent("À examiner");
    expect(screen.getByRole("heading", { name: "Nouveau mois de données" })).toBeInTheDocument();
    expect(screen.getByRole("heading", { name: "Prix révisés" })).toBeInTheDocument();
    const details = screen.getByText(/Détails/).closest("details");
    expect(details).not.toBeNull();
    expect(details).not.toHaveAttribute("open");
    const tableau = within(details as HTMLElement).getByRole("table");
    expect(tableau).toHaveTextContent("Kaya");
    expect(tableau).toHaveTextContent("mil (libellé API)");
    expect(tableau).toHaveTextContent("octobre 2026");
  });
});

describe("ApercuPrevisions", () => {
  const h3 = [ligne(), ligne({ market_id: 2, marche: "Dori", prevision: null, borne_basse: null, borne_haute: null, variation_pct: null, motif_absence: "Pas de prix récent" })];
  const h4 = [ligne({ horizon: 4, mois_cible: "2027-03", marche: "Titao", market_id: 3 })];

  test("mention de l'aperçu, bascule 3 mois / 4 mois, sans sélection", async () => {
    render(<ApercuPrevisions apercuH3={h3} apercuH4={h4} />);
    expect(MENTION_APERCU).toBe(`Aperçu${NBSP}: ces prévisions ne sont visibles d'aucun analyste tant qu'elles ne sont pas publiées.`);
    expect(screen.getByText(plat(MENTION_APERCU))).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "3 mois" })).toHaveAttribute("aria-pressed", "true");
    expect(screen.getAllByText("Kaya").length).toBeGreaterThan(0);
    expect(screen.queryAllByRole("checkbox", { name: /ma sélection/ })).toHaveLength(0);
    expect(screen.queryByText("Ma sélection")).toBeNull();
    await userEvent.click(screen.getByRole("button", { name: "4 mois" }));
    expect(screen.getByRole("button", { name: "4 mois" })).toHaveAttribute("aria-pressed", "true");
    expect(screen.getAllByText("Titao").length).toBeGreaterThan(0);
    expect(screen.queryByText("Kaya")).toBeNull();
  });

  test("ligne sans prévision : le motif de l'API, jamais une case vide ni 0", () => {
    render(<ApercuPrevisions apercuH3={h3} apercuH4={h4} />);
    expect(screen.getAllByText("Pas de prix récent").length).toBeGreaterThan(0);
  });

  test("publication déjà publiée : pas de mention d'aperçu", () => {
    render(<ApercuPrevisions apercuH3={h3} apercuH4={h4} statut="publiee" />);
    expect(screen.queryByText(plat(MENTION_APERCU))).toBeNull();
    expect(screen.getByText(/Prévisions publiées/)).toBeInTheDocument();
  });

  test("horizon sans prévision : message explicite", async () => {
    render(<ApercuPrevisions apercuH3={h3} apercuH4={[]} />);
    await userEvent.click(screen.getByRole("button", { name: "4 mois" }));
    expect(screen.getByText(/Aucune prévision à 4 mois/)).toBeInTheDocument();
  });
});
