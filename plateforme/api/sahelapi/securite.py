"""Sécurité : mots de passe (Argon2id), sessions, contrôle d'origine, limitation des tentatives."""
import hashlib
import secrets
from datetime import datetime, timedelta, timezone

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError
from fastapi import Depends, HTTPException, Request
from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from .config import reglages
from .db import session
from .modeles import Compte, SessionCompte, Tentative

NOM_COOKIE = "sp_session"
MESSAGE_LIMITE = "Trop de tentatives, réessayez dans 15 minutes."

_hacheur = PasswordHasher()  # Argon2id, paramètres par défaut d'argon2-cffi
_HASH_FACTICE: str | None = None


def normaliser_courriel(c: str) -> str:
    """Forme canonique d'un courriel : sans espaces autour, en minuscules."""
    return c.strip().lower()


def hacher(mdp: str) -> str:
    return _hacheur.hash(mdp)


def verifier(hash_: str, mdp: str) -> bool:
    try:
        return _hacheur.verify(hash_, mdp)
    except (VerificationError, InvalidHashError):
        return False


def verifier_factice(mdp: str) -> None:
    """Vérification Argon2 sans compte, pour que le temps de réponse ne révèle pas l'existence d'un courriel."""
    global _HASH_FACTICE
    if _HASH_FACTICE is None:
        _HASH_FACTICE = hacher(secrets.token_urlsafe(16))
    verifier(_HASH_FACTICE, mdp)


def empreinte(jeton: str) -> str:
    return hashlib.sha256(jeton.encode("utf-8")).hexdigest()


def ouvrir_session(bd: Session, compte: Compte) -> str:
    """Crée une session et renvoie le jeton en clair ; seule son empreinte SHA-256 est stockée."""
    jeton = secrets.token_urlsafe(32)
    maintenant = datetime.now(timezone.utc)
    bd.execute(  # purge des sessions expirées de ce compte
        delete(SessionCompte).where(
            SessionCompte.compte_id == compte.id, SessionCompte.expire_le <= maintenant
        )
    )
    bd.add(SessionCompte(
        compte_id=compte.id, empreinte_jeton=empreinte(jeton),
        expire_le=maintenant + timedelta(hours=reglages().duree_session_heures),
    ))
    bd.commit()
    return jeton


def fermer_sessions(bd: Session, compte_id: int) -> None:
    """Supprime toutes les sessions d'un compte (sans valider la transaction)."""
    bd.execute(delete(SessionCompte).where(SessionCompte.compte_id == compte_id))


def compte_courant(request: Request, bd: Session = Depends(session)) -> Compte:
    jeton = request.cookies.get(NOM_COOKIE)
    if jeton:
        compte = bd.execute(
            select(Compte)
            .join(SessionCompte, SessionCompte.compte_id == Compte.id)
            .where(
                SessionCompte.empreinte_jeton == empreinte(jeton),
                SessionCompte.expire_le > func.now(),
                Compte.statut == "actif",
            )
        ).scalar_one_or_none()
        if compte is not None:
            return compte
    raise HTTPException(401, "Session absente ou expirée")


def administrateur(compte: Compte = Depends(compte_courant)) -> Compte:
    if compte.role != "administrateur":
        raise HTTPException(403, "Accès réservé aux administrateurs")
    return compte


def origine_controlee(request: Request) -> None:
    """Protection CSRF : les requêtes qui modifient l'état doivent venir de l'origine web attendue."""
    if request.method in ("POST", "PUT", "PATCH", "DELETE"):
        if request.headers.get("origin") != reglages().origine_web:
            raise HTTPException(403, "Origine refusée")


def adresse_ip(request: Request) -> str:
    return request.client.host if request.client else "inconnue"


def enregistrer_tentative(
    bd: Session, type: str, ip: str, courriel: str | None = None, reussie: bool = False
) -> None:
    """Enregistre une tentative et valide la transaction (y compris quand la requête échoue ensuite)."""
    bd.add(Tentative(
        type=type, ip=ip[:45], reussie=reussie,
        courriel=normaliser_courriel(courriel)[:254] if courriel else None,
    ))
    bd.commit()


def limiter(bd: Session, type: str, ip: str, courriel: str | None = None) -> None:
    """Lève 429 si la limite est atteinte (les échecs de connexion, ou toutes les demandes des autres types)."""
    maintenant = datetime.now(timezone.utc)
    if type == "connexion":
        depuis = maintenant - timedelta(minutes=15)
        base = select(func.count()).select_from(Tentative).where(
            Tentative.type == "connexion", Tentative.reussie.is_(False), Tentative.le > depuis
        )
        if courriel is not None:
            n = bd.execute(base.where(Tentative.courriel == normaliser_courriel(courriel))).scalar_one()
            if n >= 5:
                raise HTTPException(429, MESSAGE_LIMITE)
        if bd.execute(base.where(Tentative.ip == ip[:45])).scalar_one() >= 30:
            raise HTTPException(429, MESSAGE_LIMITE)
    else:
        depuis = maintenant - timedelta(hours=1)
        n = bd.execute(
            select(func.count()).select_from(Tentative).where(
                Tentative.type == type, Tentative.ip == ip[:45], Tentative.le > depuis
            )
        ).scalar_one()
        if n >= 5:
            raise HTTPException(429, MESSAGE_LIMITE)
