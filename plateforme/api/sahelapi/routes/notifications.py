"""Désabonnement des courriels de publication (route publique, sans session).

Le jeton voyage seulement dans le corps du courriel puis dans le corps de cette requête POST : il
n'apparaît jamais dans une URL de l'API (ni donc dans un journal d'accès) et n'est jamais journalisé.
Une requête GET (aperçu de messagerie, antivirus) ne change rien : seule la méthode POST existe.
"""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from .. import notifications, securite
from ..db import session
from ..schemas import DesabonnementEntree, MessageSortie

routeur = APIRouter(prefix="/notifications")


@routeur.post("/desabonnement", response_model=MessageSortie)
def desabonnement(
    entree: DesabonnementEntree, bd: Session = Depends(session), ip: str = Depends(securite.adresse_ip),
) -> dict:
    """Passe la préférence du compte du lien à faux (idempotent) ; 404 si le lien est inconnu.

    Contrôle d'origine (dépendance de l'application) et limitation des tentatives par adresse IP,
    comme les autres routes publiques.
    """
    securite.limiter(bd, "desabonnement", ip)
    if not notifications.desabonner(bd, entree.jeton):
        raise HTTPException(404, notifications.MSG_LIEN_INVALIDE)
    return {"message": notifications.MSG_DESABONNEMENT}
