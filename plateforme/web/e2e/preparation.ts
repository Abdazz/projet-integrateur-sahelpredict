import { randomBytes } from "node:crypto";
import { mkdirSync } from "node:fs";
import path from "node:path";
import { request } from "@playwright/test";
import {
  COURRIEL,
  COURRIEL_ADMIN,
  DOMAINE_DEMANDES,
  DOSSIER_TMP,
  ETAT_SESSION,
  ETAT_SESSION_ADMIN,
  ORIGINE,
  dansService,
} from "./aides";

function dansApi(args: string[], entree?: string, env: string[] = []): string {
  return dansService("api", args, { entree, env });
}

/**
 * Réinitialise le mot de passe d'un compte de test (courriel et mot de passe passés par l'environnement, jamais par
 * la ligne de commande), le rend actif avec le rôle attendu, vide sa sélection, retire ses marchés suivis et ses
 * lignes d'envoi de courriel, désactive la préférence de notification (valeur par défaut) et ferme ses sessions.
 */
const REINITIALISER = `
import os
from sqlalchemy import delete, select
from sahelapi.db import SessionLocal
from sahelapi.modeles import Compte, Favori, Notification, Selection, SessionCompte
from sahelapi.securite import hacher
with SessionLocal() as bd:
    c = bd.execute(select(Compte).where(Compte.courriel == os.environ["E2E_COURRIEL"])).scalar_one()
    c.hash_mdp = hacher(os.environ["E2E_MDP"])
    c.statut = "actif"
    c.role = os.environ["E2E_ROLE"]
    c.notifications_publication = False
    c.notifications_activees_le = None
    bd.execute(delete(Selection).where(Selection.compte_id == c.id))
    bd.execute(delete(Favori).where(Favori.compte_id == c.id))
    bd.execute(delete(Notification).where(Notification.compte_id == c.id))
    bd.execute(delete(SessionCompte).where(SessionCompte.compte_id == c.id))
    bd.commit()
`;

/**
 * Restes d'une exécution interrompue : demandes d'accès des tests (domaine réservé) et tentatives associées.
 * La suppression passe par le service des comptes (sélections, sessions, tentatives, courriel retiré du journal).
 */
const NETTOYER_DEMANDES = `
import os
from sqlalchemy import delete, select
from sahelapi import gestion_comptes
from sahelapi.db import SessionLocal
from sahelapi.modeles import Compte, Tentative
suffixe = "@" + os.environ["E2E_DOMAINE"]
with SessionLocal() as bd:
    for c in bd.execute(select(Compte).where(Compte.courriel.endswith(suffixe))).scalars().all():
        if c.statut in ("en_attente", "actif"):
            c.statut = "desactive"
            bd.flush()
        gestion_comptes.supprimer(bd, c)
    bd.execute(delete(Tentative).where(Tentative.type == "demande_acces", Tentative.courriel.endswith(suffixe)))
    bd.commit()
`;

function preparerCompte(courriel: string, mdp: string, admin: boolean, nom: string, lister: string): void {
  if (lister.split("\n").some((ligne) => ligne.split("\t")[0] === courriel)) {
    dansApi(["python", "-"], REINITIALISER, [
      `E2E_COURRIEL=${courriel}`,
      `E2E_ROLE=${admin ? "administrateur" : "utilisateur"}`,
      // Valeur lue dans l'environnement du processus docker (jamais écrite sur la ligne de commande).
      "E2E_MDP",
    ]);
    return;
  }
  // getpass lit l'entrée standard hors terminal : saisie et confirmation, sans mot de passe en argument.
  dansApi(
    ["python", "-m", "taches.comptes", "creer", courriel, "--nom", nom,
      "--organisation", "SahelPredict", "--fonction", "Tests automatiques", ...(admin ? ["--admin"] : [])],
    `${mdp}\n${mdp}\n`,
  );
}

async function enregistrerSession(courriel: string, mdp: string, fichier: string): Promise<void> {
  const api = await request.newContext({ baseURL: ORIGINE });
  const reponse = await api.post("/api/v1/auth/connexion", {
    data: { courriel, mot_de_passe: mdp },
    headers: { origin: ORIGINE },
  });
  if (!reponse.ok()) throw new Error(`Connexion e2e impossible pour ${courriel} (statut ${reponse.status()})`);
  await api.storageState({ path: fichier });
  await api.dispose();
}

/**
 * Configuration globale : base initialisée (idempotent, insertion seule), compte analyste e2e et compte
 * administrateur e2e créés ou remis à zéro, restes de demandes d'accès supprimés, sessions ouvertes enregistrées
 * pour les tests qui n'en font pas l'objet. Mots de passe tirés au hasard à chaque exécution (jamais affichés).
 */
export default async function preparation(): Promise<void> {
  if (!process.env.SAHELPREDICT_E2E_MDP) {
    process.env.SAHELPREDICT_E2E_MDP = `E2e-${randomBytes(18).toString("base64url")}`;
  }
  if (!process.env.SAHELPREDICT_E2E_MDP_ADMIN) {
    process.env.SAHELPREDICT_E2E_MDP_ADMIN = `E2e-A-${randomBytes(18).toString("base64url")}`;
  }
  const mdp = process.env.SAHELPREDICT_E2E_MDP;
  const mdpAdmin = process.env.SAHELPREDICT_E2E_MDP_ADMIN;

  dansApi(["python", "-m", "taches.initialiser"]);
  dansApi(["python", "-"], NETTOYER_DEMANDES, [`E2E_DOMAINE=${DOMAINE_DEMANDES}`]);

  const lister = dansApi(["python", "-m", "taches.comptes", "lister"]);
  process.env.E2E_MDP = mdp;
  preparerCompte(COURRIEL, mdp, false, "Compte e2e", lister);
  process.env.E2E_MDP = mdpAdmin;
  preparerCompte(COURRIEL_ADMIN, mdpAdmin, true, "Administrateur e2e", lister);
  delete process.env.E2E_MDP;

  mkdirSync(path.dirname(ETAT_SESSION), { recursive: true });
  mkdirSync(DOSSIER_TMP, { recursive: true });
  await enregistrerSession(COURRIEL, mdp, ETAT_SESSION);
  await enregistrerSession(COURRIEL_ADMIN, mdpAdmin, ETAT_SESSION_ADMIN);
}
