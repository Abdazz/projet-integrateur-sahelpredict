import { rmSync } from "node:fs";
import { COURRIEL, COURRIEL_ADMIN, ETAT_SESSION, ETAT_SESSION_ADMIN, dansService } from "./aides";

/**
 * Ferme les sessions des comptes de test, désactive le compte administrateur e2e (il ne reste jamais actif entre
 * deux exécutions ; la préparation suivante le réactive) et supprime les fichiers de session (cookies).
 */
const FERMER = `
import os
from sqlalchemy import delete, select
from sahelapi.db import SessionLocal
from sahelapi.modeles import Compte, SessionCompte
with SessionLocal() as bd:
    for courriel in (os.environ["E2E_COURRIEL"], os.environ["E2E_COURRIEL_ADMIN"]):
        c = bd.execute(select(Compte).where(Compte.courriel == courriel)).scalar_one_or_none()
        if c is None:
            continue
        bd.execute(delete(SessionCompte).where(SessionCompte.compte_id == c.id))
        if courriel == os.environ["E2E_COURRIEL_ADMIN"]:
            c.statut = "desactive"
    bd.commit()
`;

export default async function nettoyage(): Promise<void> {
  try {
    dansService("api", ["python", "-"], {
      entree: FERMER,
      env: [`E2E_COURRIEL=${COURRIEL}`, `E2E_COURRIEL_ADMIN=${COURRIEL_ADMIN}`],
    });
  } finally {
    rmSync(ETAT_SESSION_ADMIN, { force: true });
    rmSync(ETAT_SESSION, { force: true });
  }
}
