import { rmSync } from "node:fs";
import { COURRIEL, COURRIEL_ADMIN, ETAT_SESSION, ETAT_SESSION_ADMIN, dansService } from "./aides";

/**
 * Ferme les sessions des comptes de test, retire leurs marchés suivis et leurs lignes d'envoi de courriel, remet leur
 * préférence de notification à sa valeur par défaut (désactivée), désactive le compte administrateur e2e (il ne reste
 * jamais actif entre deux exécutions ; la préparation suivante le réactive) et supprime les fichiers de session (cookies).
 */
const FERMER = `
import os
from sqlalchemy import delete, select
from sahelapi.db import SessionLocal
from sahelapi.modeles import Compte, Favori, Notification, SessionCompte
with SessionLocal() as bd:
    for courriel in (os.environ["E2E_COURRIEL"], os.environ["E2E_COURRIEL_ADMIN"]):
        c = bd.execute(select(Compte).where(Compte.courriel == courriel)).scalar_one_or_none()
        if c is None:
            continue
        bd.execute(delete(SessionCompte).where(SessionCompte.compte_id == c.id))
        bd.execute(delete(Favori).where(Favori.compte_id == c.id))
        bd.execute(delete(Notification).where(Notification.compte_id == c.id))
        c.notifications_publication = False
        c.notifications_activees_le = None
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
