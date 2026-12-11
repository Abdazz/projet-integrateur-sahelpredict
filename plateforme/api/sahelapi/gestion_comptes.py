"""Service partagé de gestion des comptes (API d'administration et ligne de commande).

Chaque fonction valide sa transaction et journalise l'opération dans la même transaction
(politique fail-closed). ``acteur_id=None`` désigne la ligne de commande. Les opérations qui
touchent au rôle ou à l'état d'un compte prennent le verrou
``pg_advisory_xact_lock(hashtext('sahelpredict:administrateurs'))`` puis relisent l'acteur et la
cible : deux administrateurs qui se rétrogradent mutuellement sont sérialisés, et il reste
toujours au moins un administrateur actif.
"""
import functools
import secrets
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone

from sqlalchemy import delete, func, or_, select, text, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from . import courriel as courriels
from . import libelles
from .audit import journaliser
from .config import reglages
from .confiance import NBSP
from .modeles import Compte, EntreeJournal, JetonReinitialisation, Tentative
from .schemas import controler_motif_refus, courriel_plausible
from .securite import (
    creer_jeton_reinitialisation, empreinte, fermer_sessions, hacher, normaliser_courriel,
    supprimer_jetons_inutilises,
)

LONGUEUR_MIN_MDP = 12
DUREE_LIEN_ACCES = timedelta(hours=72)
ROLES = ("utilisateur", "administrateur")
ORIGINE_CLI = {"origine": "ligne_de_commande"}


class ErreurCompte(Exception):
    """Erreur de gestion d'un compte (message destiné à l'opérateur)."""


class CompteInconnu(ErreurCompte):
    """Le compte visé n'existe pas (ou plus)."""


class ActionInterdite(ErreurCompte):
    """Opération refusée par un garde-fou (traduite en 409 par l'API, 403 pour l'acteur déchu)."""


class AccesRefuse(ActionInterdite):
    """L'acteur n'est plus un administrateur actif (traduite en 403 par l'API)."""


class CompteExistant(ActionInterdite):
    """Le courriel est déjà celui d'un compte (traduite en 409 par l'API)."""


@dataclass(frozen=True)
class LienAcces:
    """Lien d'accès remis à l'administrateur (jamais journalisé) : adresse, expiration et envoi par courriel."""

    adresse: str
    expire_le: datetime
    courriel_envoye: bool = False


def _transaction(f):
    """Annule la transaction (et libère le verrou) si l'opération échoue."""

    @functools.wraps(f)
    def enveloppe(bd: Session, *args, **kwargs):
        try:
            return f(bd, *args, **kwargs)
        except BaseException:
            bd.rollback()
            raise

    return enveloppe


def _details(acteur_id: int | None, **autres) -> dict:
    return {**(ORIGINE_CLI if acteur_id is None else {}), **autres}


def _cible(compte: Compte) -> str:
    return f"compte:{compte.id}"


def _relire(bd: Session, id_: int) -> Compte | None:
    return bd.execute(
        select(Compte).where(Compte.id == id_).execution_options(populate_existing=True)
    ).scalar_one_or_none()


def _verifier_acteur(bd: Session, acteur_id: int | None) -> None:
    """Prend le verrou des administrateurs et vérifie que l'acteur (s'il y en a un) l'est toujours."""
    bd.execute(text("SELECT pg_advisory_xact_lock(hashtext('sahelpredict:administrateurs'))"))
    if acteur_id is not None:
        acteur = _relire(bd, acteur_id)
        if acteur is None or acteur.role != "administrateur" or acteur.statut != "actif":
            raise AccesRefuse("Accès réservé aux administrateurs")


def _verrouiller(bd: Session, compte: Compte, acteur_id: int | None) -> Compte:
    """Prend le verrou des administrateurs, relit l'acteur et la cible et renvoie la cible à jour."""
    _verifier_acteur(bd, acteur_id)
    cible = _relire(bd, compte.id)
    if cible is None:
        raise CompteInconnu(f"Compte inconnu{NBSP}: n° {compte.id}.")
    return cible


def _exiger_statut(compte: Compte, attendu: str, formule: str) -> None:
    if compte.statut != attendu:
        raise ActionInterdite(
            f"Le compte {compte.courriel} n'est pas {formule} "
            f"(statut{NBSP}: {libelles.STATUTS_COMPTE[compte.statut]})."
        )


def lien_reinitialisation(jeton: str) -> str:
    """Lien de la page où l'intéressé choisit son mot de passe avec ``jeton`` (usage unique)."""
    return f"{reglages().url_web}/reinitialiser?jeton={jeton}"


def _courriel_ouverture(compte: Compte, jeton: str, introduction: str) -> bool:
    """Courriel d'ouverture d'accès (lien de 72 h) ; ses erreurs sont absorbées (type seul journalisé).
    Renvoie vrai si le courriel est parti."""
    return courriels.envoyer_sans_erreur(
        compte.courriel, "Votre accès à SahelPredict est ouvert",
        f"Bonjour {compte.nom},\n\n{introduction} "
        f"Pour choisir votre mot de passe et vous connecter, ouvrez ce lien, valable 72 heures{NBSP}:"
        f"\n\n{lien_reinitialisation(jeton)}\n\n"
        f"Passé ce délai, utilisez «{NBSP}Mot de passe oublié{NBSP}» sur la page de connexion."
        "\n\nL'équipe SahelPredict\n",
    )


def _est_admin_actif(compte: Compte) -> bool:
    return compte.role == "administrateur" and compte.statut == "actif"


def _garder_un_administrateur(bd: Session, compte: Compte) -> None:
    """Refuse l'opération qui retirerait ``compte`` des administrateurs actifs s'il est le dernier."""
    if _est_admin_actif(compte):
        restants = bd.execute(
            select(func.count()).select_from(Compte).where(
                Compte.role == "administrateur", Compte.statut == "actif", Compte.id != compte.id
            )
        ).scalar_one()
        if restants == 0:
            raise ActionInterdite("Au moins un administrateur actif doit rester.")


def trouver(bd: Session, courriel: str) -> Compte:
    compte = bd.execute(
        select(Compte).where(Compte.courriel == normaliser_courriel(courriel))
    ).scalar_one_or_none()
    if compte is None:
        raise ErreurCompte(f"Aucun compte pour {normaliser_courriel(courriel)}.")
    return compte


def requete_comptes(
    statut: str | None = None, recherche: str | None = None, suppression_demandee: bool | None = None,
):
    """Requête filtrée des comptes, du plus ancien au plus récent."""
    requete = select(Compte).order_by(Compte.cree_le, Compte.id)
    if statut:
        requete = requete.where(Compte.statut == statut)
    if suppression_demandee is True:
        requete = requete.where(Compte.suppression_demandee_le.is_not(None))
    elif suppression_demandee is False:
        requete = requete.where(Compte.suppression_demandee_le.is_(None))
    terme = (recherche or "").strip()
    if terme:
        motif = "%" + terme.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_") + "%"
        requete = requete.where(or_(*(
            colonne.ilike(motif, escape="\\")
            for colonne in (Compte.nom, Compte.courriel, Compte.organisation)
        )))
    return requete


def lister(
    bd: Session, statut: str | None = None, recherche: str | None = None,
    suppression_demandee: bool | None = None,
) -> list[Compte]:
    return list(bd.execute(requete_comptes(statut, recherche, suppression_demandee)).scalars())


@_transaction
def valider(bd: Session, compte: Compte, acteur_id: int | None = None, ip: str | None = None) -> Compte:
    """Active un compte en attente et envoie le lien (72 h) par lequel l'intéressé choisit son mot
    de passe : le demandeur n'en a pas encore, et ce lien prouve qu'il possède la boîte. L'échec
    d'envoi n'annule rien (l'intéressé peut alors utiliser « Mot de passe oublié »)."""
    compte = _verrouiller(bd, compte, acteur_id)
    _exiger_statut(compte, "en_attente", "en attente")
    compte.statut = "actif"
    compte.valide_le = datetime.now(timezone.utc)
    jeton = creer_jeton_reinitialisation(bd, compte.id, DUREE_LIEN_ACCES)
    journaliser(bd, "compte_valide", acteur_id=acteur_id, cible=_cible(compte),
                details=_details(acteur_id), ip=ip)
    bd.commit()
    _courriel_ouverture(compte, jeton, "Votre demande d'accès à SahelPredict a été acceptée.")
    return compte


@_transaction
def refuser(
    bd: Session, compte: Compte, motif: str = "", acteur_id: int | None = None, ip: str | None = None,
) -> Compte:
    """Refuse une demande d'accès en attente, conserve le motif (retours à la ligne permis) et en
    informe l'intéressé. Le motif est facultatif en ligne de commande, obligatoire par l'API."""
    motif = (motif or "").strip()
    if motif:
        try:
            motif = controler_motif_refus(motif)
        except ValueError as e:
            raise ErreurCompte(str(e)) from None
    compte = _verrouiller(bd, compte, acteur_id)
    _exiger_statut(compte, "en_attente", "en attente")
    compte.statut = "refuse"
    compte.motif_refus = motif or None
    compte.refuse_le = datetime.now(timezone.utc)
    journaliser(bd, "compte_refuse", acteur_id=acteur_id, cible=_cible(compte),
                details=_details(acteur_id), ip=ip)
    bd.commit()
    ligne_motif = f"\n\nMotif{NBSP}: {motif}" if motif else ""
    courriels.envoyer_sans_erreur(
        compte.courriel, "Votre demande d'accès à SahelPredict",
        f"Bonjour {compte.nom},\n\nAprès examen, votre demande d'accès à SahelPredict n'a pas "
        f"pu être acceptée.{ligne_motif}\n\nPour toute question, répondez à l'équipe qui vous a "
        "communiqué l'adresse de la plateforme.\n\nL'équipe SahelPredict\n",
    )
    return compte


@_transaction
def desactiver(bd: Session, compte: Compte, acteur_id: int | None = None, ip: str | None = None) -> Compte:
    """Désactive un compte actif et ferme immédiatement ses sessions et ses jetons."""
    if acteur_id is not None and acteur_id == compte.id:
        _verrouiller(bd, compte, acteur_id)
        raise ActionInterdite("Vous ne pouvez pas désactiver votre propre compte.")
    compte = _verrouiller(bd, compte, acteur_id)
    _exiger_statut(compte, "actif", "actif")
    _garder_un_administrateur(bd, compte)
    compte.statut = "desactive"
    fermer_sessions(bd, compte.id)
    supprimer_jetons_inutilises(bd, compte.id)
    journaliser(bd, "compte_desactive", acteur_id=acteur_id, cible=_cible(compte),
                details=_details(acteur_id), ip=ip)
    bd.commit()
    return compte


@_transaction
def reactiver(bd: Session, compte: Compte, acteur_id: int | None = None, ip: str | None = None) -> Compte:
    """Réactive un compte désactivé (ses anciennes sessions ne sont pas rétablies)."""
    compte = _verrouiller(bd, compte, acteur_id)
    _exiger_statut(compte, "desactive", "désactivé")
    compte.statut = "actif"
    journaliser(bd, "compte_reactive", acteur_id=acteur_id, cible=_cible(compte),
                details=_details(acteur_id), ip=ip)
    bd.commit()
    return compte


@_transaction
def changer_role(
    bd: Session, compte: Compte, role: str, acteur_id: int | None = None, ip: str | None = None,
) -> Compte:
    if role not in ROLES:
        raise ErreurCompte(f"Rôle inconnu{NBSP}: {role}.")
    compte = _verrouiller(bd, compte, acteur_id)
    avant = compte.role
    if avant == role:
        bd.rollback()
        return compte
    if role == "utilisateur":
        if acteur_id is not None and acteur_id == compte.id:
            raise ActionInterdite("Vous ne pouvez pas retirer votre propre rôle d'administrateur.")
        _garder_un_administrateur(bd, compte)
    compte.role = role
    journaliser(bd, "role_change", acteur_id=acteur_id, cible=_cible(compte),
                details=_details(acteur_id, avant=avant, apres=role), ip=ip)
    bd.commit()
    return compte


@_transaction
def supprimer(
    bd: Session, compte: Compte, acteur_id: int | None = None, ip: str | None = None,
    origine: str | None = None,
) -> int:
    """Supprime un compte refusé, désactivé ou dont la suppression a été demandée (P8).

    Ses sélections, sessions et jetons partent par cascade ; ses tentatives (courriel saisi) sont
    supprimées et la clé ``courriel`` est retirée des détails du journal. L'entrée
    ``compte_supprime`` ne garde que l'identifiant (et ``origine``, par exemple « purge », si donnée).
    """
    if acteur_id is not None and acteur_id == compte.id:
        _verrouiller(bd, compte, acteur_id)
        raise ActionInterdite("Vous ne pouvez pas supprimer votre propre compte depuis l'administration.")
    compte = _verrouiller(bd, compte, acteur_id)
    if not (compte.statut in ("refuse", "desactive") or compte.suppression_demandee_le is not None):
        raise ActionInterdite(
            "Suppression possible seulement pour un compte refusé, désactivé ou dont la suppression "
            "a été demandée."
        )
    _garder_un_administrateur(bd, compte)
    id_, courriel = compte.id, compte.courriel
    bd.execute(delete(Tentative).where(Tentative.courriel == courriel))
    bd.execute(
        update(EntreeJournal)
        .where(EntreeJournal.details["courriel"].astext == courriel)
        .values(details=EntreeJournal.details.op("-")("courriel"))
    )
    bd.delete(compte)
    bd.flush()
    journaliser(bd, "compte_supprime", acteur_id=acteur_id, cible=f"compte:{id_}",
                details={"origine": origine} if origine else {}, ip=ip)
    bd.commit()
    return id_


@_transaction
def creer(
    bd: Session, courriel: str, nom: str, organisation: str, fonction: str,
    mot_de_passe: str, admin: bool = False,
) -> Compte:
    """Crée directement un compte actif (administrateur si ``admin``), depuis la ligne de commande."""
    courriel = normaliser_courriel(courriel)
    try:
        courriel_plausible(courriel)
    except ValueError:
        raise ErreurCompte("Courriel invalide.") from None
    if len(mot_de_passe) < LONGUEUR_MIN_MDP:
        raise ErreurCompte(f"Le mot de passe doit comporter au moins {LONGUEUR_MIN_MDP} caractères.")
    if bd.execute(select(Compte.id).where(Compte.courriel == courriel)).first():
        raise ErreurCompte(f"Un compte existe déjà pour {courriel}.")
    compte = Compte(
        courriel=courriel, nom=nom, organisation=organisation, fonction=fonction,
        motif="Compte créé en ligne de commande", hash_mdp=hacher(mot_de_passe),
        role="administrateur" if admin else "utilisateur", statut="actif",
        valide_le=datetime.now(timezone.utc),
    )
    bd.add(compte)
    try:
        bd.flush()
    except IntegrityError:
        raise ErreurCompte(f"Un compte existe déjà pour {courriel}.") from None
    # Aucune action « compte_cree » : un compte créé ainsi est validé d'emblée.
    journaliser(bd, "compte_valide", cible=_cible(compte),
                details={**ORIGINE_CLI, "creation": True, "role": compte.role})
    bd.commit()
    return compte


def _courriel_nouveau(bd: Session, courriel: str) -> str:
    """Courriel normalisé, plausible et encore libre (sinon ``ErreurCompte`` ou ``CompteExistant``)."""
    courriel = normaliser_courriel(courriel)
    try:
        courriel_plausible(courriel)
    except ValueError:
        raise ErreurCompte("Courriel invalide.") from None
    if bd.execute(select(Compte.id).where(Compte.courriel == courriel)).first():
        raise CompteExistant(f"Un compte existe déjà pour {courriel}.")
    return courriel


def _creer_lien(bd: Session, compte_id: int) -> tuple[str, datetime]:
    """Nouveau jeton d'accès (usage unique, 72 h ; les précédents non utilisés sont supprimés) et son
    expiration. Ne valide pas la transaction."""
    jeton = creer_jeton_reinitialisation(bd, compte_id, DUREE_LIEN_ACCES)
    bd.flush()
    expire_le = bd.execute(
        select(JetonReinitialisation.expire_le).where(JetonReinitialisation.empreinte == empreinte(jeton))
    ).scalar_one()
    return jeton, expire_le


@_transaction
def inviter_compte(
    bd: Session, courriel: str, nom: str, organisation: str, fonction: str, admin: bool = False,
    acteur_id: int | None = None, ip: str | None = None,
) -> tuple[Compte, LienAcces]:
    """Crée un compte actif sur invitation et renvoie ``(compte, lien)``.

    Le compte reçoit une empreinte aléatoire inutilisable : la personne choisit son mot de passe par le
    lien (usage unique, 72 h), que l'administrateur lui transmet par ses propres moyens. Si les courriels
    sont actifs, le même lien part aussi par courriel (garde-fou des adresses compris). Le journal
    (``compte_invite``, acteur et adresse IP pour l'administration web, origine « ligne de commande »
    sinon) ne contient jamais le jeton.
    """
    _verifier_acteur(bd, acteur_id)
    courriel = _courriel_nouveau(bd, courriel)
    compte = Compte(
        courriel=courriel, nom=nom, organisation=organisation, fonction=fonction,
        motif="Compte créé sur invitation", hash_mdp=hacher(secrets.token_urlsafe(32)),
        role="administrateur" if admin else "utilisateur", statut="actif",
        valide_le=datetime.now(timezone.utc),
    )
    bd.add(compte)
    try:
        bd.flush()
    except IntegrityError:
        raise CompteExistant(f"Un compte existe déjà pour {courriel}.") from None
    jeton, expire_le = _creer_lien(bd, compte.id)
    journaliser(bd, "compte_invite", acteur_id=acteur_id, cible=_cible(compte),
                details=_details(acteur_id, role=compte.role), ip=ip)
    bd.commit()
    envoye = bool(reglages().courriels_actifs) and _courriel_ouverture(
        compte, jeton, "Un compte SahelPredict a été créé pour vous par l'équipe."
    )
    return compte, LienAcces(lien_reinitialisation(jeton), expire_le, envoye)


def inviter(
    bd: Session, courriel: str, nom: str, organisation: str, fonction: str, admin: bool = False,
) -> tuple[Compte, str]:
    """Ligne de commande : comme ``inviter_compte``, renvoie ``(compte, adresse du lien)``."""
    compte, lien = inviter_compte(bd, courriel, nom, organisation, fonction, admin)
    return compte, lien.adresse


@_transaction
def nouveau_lien(
    bd: Session, compte: Compte, acteur_id: int | None = None, ip: str | None = None,
) -> LienAcces:
    """Crée un nouveau lien d'accès (usage unique, 72 h) pour un compte actif et le renvoie ; les liens
    précédents non utilisés sont invalidés. Rien n'est envoyé : l'administrateur transmet le lien par ses
    propres moyens. Journal ``lien_acces_cree`` (sans le jeton)."""
    cible = _verrouiller(bd, compte, acteur_id)  # sérialisé avec une désactivation simultanée
    if cible.statut != "actif":
        raise ActionInterdite("Lien possible seulement pour un compte actif.")
    jeton, expire_le = _creer_lien(bd, cible.id)
    journaliser(bd, "lien_acces_cree", acteur_id=acteur_id, cible=_cible(cible),
                details=_details(acteur_id), ip=ip)
    bd.commit()
    return LienAcces(lien_reinitialisation(jeton), expire_le)


def lien_acces(bd: Session, compte: Compte) -> str:
    """Ligne de commande : comme ``nouveau_lien``, renvoie l'adresse du lien."""
    return nouveau_lien(bd, compte).adresse
