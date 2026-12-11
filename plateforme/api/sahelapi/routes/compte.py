"""Compte de l'utilisateur connecté."""
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from sqlalchemy import delete
from sqlalchemy.orm import Session

from .. import notifications, securite
from ..db import session
from ..modeles import Compte, SessionCompte
from ..schemas import ChangementMotDePasseEntree, CompteSortie, ProfilEntree
from ..securite import compte_courant

routeur = APIRouter()


@routeur.get("/moi", response_model=CompteSortie)
def moi(compte: Compte = Depends(compte_courant)) -> Compte:
    return compte


@routeur.patch("/moi", response_model=CompteSortie)
def modifier_profil(
    entree: ProfilEntree, compte: Compte = Depends(compte_courant), bd: Session = Depends(session)
) -> Compte:
    champs = entree.model_dump(exclude_none=True)
    if "notifications_publication" in champs:  # date du consentement tenue à jour avec la préférence
        notifications.regler_preference(compte, champs.pop("notifications_publication"))
    for champ, valeur in champs.items():
        setattr(compte, champ, valeur)
    bd.commit()
    return compte


@routeur.post("/moi/mot-de-passe", status_code=204)
def changer_mot_de_passe(
    entree: ChangementMotDePasseEntree, request: Request,
    compte: Compte = Depends(compte_courant), bd: Session = Depends(session),
    ip: str = Depends(securite.adresse_ip),
) -> Response:
    """Change le mot de passe ; la session courante est conservée, les autres sont fermées.

    Les essais du mot de passe actuel sont limités comme les connexions (mêmes compteurs).
    """
    tentative_id = securite.limiter(bd, "connexion", ip, compte.courriel)
    if not securite.verifier(compte.hash_mdp, entree.actuel):
        raise HTTPException(400, "Le mot de passe actuel est incorrect.")
    securite.marquer_reussie(bd, tentative_id)
    compte.hash_mdp = securite.hacher(entree.nouveau)
    bd.execute(
        delete(SessionCompte).where(
            SessionCompte.compte_id == compte.id,
            SessionCompte.empreinte_jeton != securite.empreinte(request.cookies[securite.NOM_COOKIE]),
        )
    )
    securite.supprimer_jetons_inutilises(bd, compte.id)  # liens de réinitialisation en attente
    bd.commit()
    return Response(status_code=204)


@routeur.post("/moi/demande-suppression", status_code=204)
def demander_suppression(
    compte: Compte = Depends(compte_courant), bd: Session = Depends(session)
) -> Response:
    """Enregistre la demande ; l'administrateur supprime le compte hors ligne."""
    if compte.suppression_demandee_le is None:  # la date de la première demande est conservée
        compte.suppression_demandee_le = datetime.now(timezone.utc)
    bd.commit()
    return Response(status_code=204)
