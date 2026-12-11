import { execFileSync } from "node:child_process";
import { randomBytes } from "node:crypto";
import { mkdirSync } from "node:fs";
import path from "node:path";
import { request } from "@playwright/test";
import { COURRIEL, ETAT_SESSION, ORIGINE } from "./aides";

const COMPOSE = path.resolve(__dirname, "../../docker-compose.yml");

function dansApi(args: string[], entree?: string, env: string[] = []): string {
  return execFileSync(
    "docker",
    ["compose", "-f", COMPOSE, "exec", "-T", ...env.flatMap((v) => ["-e", v]), "api", ...args],
    { input: entree, encoding: "utf8", stdio: ["pipe", "pipe", "pipe"] },
  );
}

/** Réinitialise le mot de passe du compte e2e et vide sa sélection (le mot de passe passe par l'environnement, jamais par la ligne de commande). */
const REINITIALISER = `
import os
from sqlalchemy import delete, select
from sahelapi.db import SessionLocal
from sahelapi.modeles import Compte, Selection, SessionCompte
from sahelapi.securite import hacher
with SessionLocal() as bd:
    c = bd.execute(select(Compte).where(Compte.courriel == "${COURRIEL}")).scalar_one()
    c.hash_mdp = hacher(os.environ["SAHELPREDICT_E2E_MDP"])
    c.statut = "actif"
    bd.execute(delete(Selection).where(Selection.compte_id == c.id))
    bd.execute(delete(SessionCompte).where(SessionCompte.compte_id == c.id))
    bd.commit()
`;

/**
 * Configuration globale : base initialisée (idempotent), compte e2e créé ou remis à zéro,
 * session ouverte enregistrée pour les tests qui n'en font pas l'objet.
 */
export default async function preparation(): Promise<void> {
  if (!process.env.SAHELPREDICT_E2E_MDP) {
    process.env.SAHELPREDICT_E2E_MDP = `E2e-${randomBytes(18).toString("base64url")}`;
  }
  const mdp = process.env.SAHELPREDICT_E2E_MDP;

  dansApi(["python", "-m", "taches.initialiser"]);

  const lister = dansApi(["python", "-m", "taches.comptes", "lister"]);
  if (lister.includes(COURRIEL)) {
    dansApi(["python", "-"], REINITIALISER, ["SAHELPREDICT_E2E_MDP"]);
  } else {
    // getpass lit l'entrée standard hors terminal : saisie et confirmation, sans mot de passe en argument.
    dansApi(
      ["python", "-m", "taches.comptes", "creer", COURRIEL, "--nom", "Compte e2e",
        "--organisation", "SahelPredict", "--fonction", "Tests automatiques"],
      `${mdp}\n${mdp}\n`,
    );
  }

  mkdirSync(path.dirname(ETAT_SESSION), { recursive: true });
  const api = await request.newContext({ baseURL: ORIGINE });
  const reponse = await api.post("/api/v1/auth/connexion", {
    data: { courriel: COURRIEL, mot_de_passe: mdp },
    headers: { origin: ORIGINE },
  });
  if (!reponse.ok()) throw new Error(`Connexion e2e impossible (statut ${reponse.status()})`);
  await api.storageState({ path: ETAT_SESSION });
  await api.dispose();
}
