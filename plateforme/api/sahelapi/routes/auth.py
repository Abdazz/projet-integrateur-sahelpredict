"""Connexion et déconnexions."""
from fastapi import APIRouter, Depends, HTTPException, Request, Response
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from .. import securite
from ..config import reglages
from ..db import session
from ..modeles import Compte, SessionCompte
from ..schemas import CompteSortie, ConnexionEntree

routeur = APIRouter(prefix="/auth")

_ERREUR_IDENTIFIANTS = "Courriel ou mot de passe incorrect."


def _poser_cookie(reponse: Response, jeton: str) -> None:
    reglages_ = reglages()
    reponse.set_cookie(
        securite.NOM_COOKIE, jeton, max_age=reglages_.duree_session_heures * 3600,
        httponly=True, samesite="lax", secure=reglages_.cookie_securise, path="/",
    )


def _effacer_cookie(reponse: Response) -> None:
    reponse.delete_cookie(
        securite.NOM_COOKIE, path="/", httponly=True, samesite="lax",
        secure=reglages().cookie_securise,
    )


@routeur.post("/connexion", response_model=CompteSortie)
def connexion(
    entree: ConnexionEntree, reponse: Response, bd: Session = Depends(session),
    ip: str = Depends(securite.adresse_ip),
) -> Compte:
    courriel = securite.normaliser_courriel(entree.courriel)
    # La tentative est enregistrée (échec) et validée AVANT le calcul Argon2 : voir securite.limiter.
    tentative_id = securite.limiter(bd, "connexion", ip, courriel)

    compte = bd.execute(select(Compte).where(Compte.courriel == courriel)).scalar_one_or_none()
    if compte is None:
        securite.verifier_factice(entree.mot_de_passe)
        ok = False
    else:
        ok = securite.verifier(compte.hash_mdp, entree.mot_de_passe)
    if not ok:
        raise HTTPException(401, _ERREUR_IDENTIFIANTS)
    # Mot de passe correct : ce n'est pas un échec de devinette (même si le compte est inactif).
    securite.marquer_reussie(bd, tentative_id)

    if compte.statut == "en_attente":
        raise HTTPException(403, "Votre demande d'accès est en cours d'examen.")
    if compte.statut != "actif":
        raise HTTPException(403, "Ce compte n'est pas actif.")

    _poser_cookie(reponse, securite.ouvrir_session(bd, compte))
    return compte


@routeur.post("/deconnexion", status_code=204)
def deconnexion(request: Request, bd: Session = Depends(session)) -> Response:
    jeton = request.cookies.get(securite.NOM_COOKIE)
    if jeton:
        bd.execute(
            delete(SessionCompte).where(
                SessionCompte.empreinte_jeton == securite.empreinte(jeton)
            )
        )
        bd.commit()
    reponse = Response(status_code=204)
    _effacer_cookie(reponse)
    return reponse


@routeur.post("/deconnexion-partout", status_code=204)
def deconnexion_partout(
    compte: Compte = Depends(securite.compte_courant), bd: Session = Depends(session)
) -> Response:
    securite.fermer_sessions(bd, compte.id)
    bd.commit()
    reponse = Response(status_code=204)
    _effacer_cookie(reponse)
    return reponse
