"""Sécurité : mots de passe (Argon2id), sessions, contrôle d'origine, limitation des tentatives."""
import hashlib
import secrets
from datetime import datetime, timedelta, timezone

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError
from fastapi import Depends, HTTPException, Request
from sqlalchemy import delete, func, select, text
from sqlalchemy.orm import Session

from .config import reglages
from .db import session
from .modeles import Compte, JetonReinitialisation, SessionCompte, Tentative

NOM_COOKIE = "sp_session"
MESSAGE_LIMITE = "Trop de tentatives, réessayez dans 15 minutes."

_hacheur = PasswordHasher()  # Argon2id, paramètres par défaut d'argon2-cffi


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


# Empreinte factice calculée à l'import (et non à la première requête, qui serait alors plus lente).
_HASH_FACTICE = hacher(secrets.token_urlsafe(16))


def verifier_factice(mdp: str) -> None:
    """Vérification Argon2 sans compte, pour que le temps de réponse ne révèle pas l'existence d'un courriel."""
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


def supprimer_jetons_inutilises(bd: Session, compte_id: int) -> None:
    """Supprime les jetons de réinitialisation non utilisés d'un compte (sans valider)."""
    bd.execute(
        delete(JetonReinitialisation).where(
            JetonReinitialisation.compte_id == compte_id,
            JetonReinitialisation.utilise_le.is_(None),
        )
    )


def creer_jeton_reinitialisation(bd: Session, compte_id: int, duree: timedelta) -> str:
    """Crée un jeton de réinitialisation (les précédents non utilisés sont supprimés) et renvoie
    sa valeur en clair ; seule son empreinte SHA-256 est stockée. Ne valide pas la transaction."""
    supprimer_jetons_inutilises(bd, compte_id)
    jeton = secrets.token_urlsafe(32)
    bd.add(JetonReinitialisation(
        compte_id=compte_id, empreinte=empreinte(jeton),
        expire_le=datetime.now(timezone.utc) + duree,
    ))
    return jeton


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


def marquer_reussie(bd: Session, tentative_id: int) -> None:
    """Passe une tentative à « réussie » (le mot de passe était correct) et valide."""
    bd.execute(text("UPDATE tentatives SET reussie = true WHERE id = :i"), {"i": tentative_id})
    bd.commit()


def _verrou(bd: Session, cle: str) -> None:
    """Verrou consultatif de transaction (libéré au COMMIT) : sérialise les requêtes de même clé."""
    bd.execute(text("SELECT pg_advisory_xact_lock(hashtext(:cle))"), {"cle": cle})


def _compter(bd: Session, type: str, depuis: datetime, echecs_seulement: bool, **filtres) -> int:
    requete = select(func.count()).select_from(Tentative).where(
        Tentative.type == type, Tentative.le > depuis
    )
    if echecs_seulement:
        requete = requete.where(Tentative.reussie.is_(False))
    for colonne, valeur in filtres.items():
        requete = requete.where(getattr(Tentative, colonne) == valeur)
    return bd.execute(requete).scalar_one()


def limiter(bd: Session, type: str, ip: str, courriel: str | None = None) -> int:
    """Contrôle la limite, enregistre la tentative (échec par défaut) et la valide ; renvoie son identifiant.

    Les verrous consultatifs pris dans un ordre fixe (courriel, puis IP) rendent le comptage et
    l'insertion atomiques : des requêtes parallèles ne peuvent pas dépasser la limite. Le COMMIT
    libère les verrous avant le calcul Argon2, qui est lent. Lève 429 sans enregistrer si la
    limite est atteinte.

    Connexion (15 min, échecs seulement) : 5 par couple courriel et IP, 20 par courriel toutes IP
    confondues, 30 par IP. Autres types : 5 demandes par IP et par heure.
    """
    ip = ip[:45]
    courriel = normaliser_courriel(courriel)[:254] if courriel else None
    maintenant = datetime.now(timezone.utc)
    if type == "connexion":
        if courriel is not None:
            _verrou(bd, f"connexion:courriel:{courriel}")
        _verrou(bd, f"connexion:ip:{ip}")
        depuis = maintenant - timedelta(minutes=15)
        refus = (
            courriel is not None and (
                _compter(bd, type, depuis, True, courriel=courriel, ip=ip) >= 5
                or _compter(bd, type, depuis, True, courriel=courriel) >= 20
            )
        ) or _compter(bd, type, depuis, True, ip=ip) >= 30
    else:
        _verrou(bd, f"{type}:ip:{ip}")
        refus = _compter(bd, type, maintenant - timedelta(hours=1), False, ip=ip) >= 5
    if refus:
        bd.rollback()
        raise HTTPException(429, MESSAGE_LIMITE)
    tentative = Tentative(type=type, ip=ip, courriel=courriel, reussie=False)
    bd.add(tentative)
    bd.commit()
    return tentative.id
