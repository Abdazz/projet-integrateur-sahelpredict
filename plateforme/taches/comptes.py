"""Gestion des comptes en ligne de commande.

Exécution (depuis plateforme/) : ``python -m taches.comptes lister|valider|refuser|desactiver|creer ...``
Pour ``creer``, le mot de passe est demandé deux fois en saisie masquée (``getpass``) : usage
interactif à privilégier. L'option ``--mot-de-passe`` existe pour les scripts, mais le mot de
passe y est visible dans la liste des processus (``ps``) et dans l'historique du shell.

Les demandes d'accès ne contiennent pas de mot de passe : ``valider`` active le compte et envoie
à l'intéressé un lien (valable 72 h) pour choisir son mot de passe, ce qui prouve qu'il possède la
boîte. Sans cette étape, la personne ne peut pas se connecter.
"""
import argparse
import getpass
import sys
from datetime import datetime, timedelta, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from sahelapi import courriel as courriels
from sahelapi.config import reglages
from sahelapi.confiance import NBSP
from sahelapi.db import SessionLocal
from sahelapi.modeles import Compte
from sahelapi.securite import (
    creer_jeton_reinitialisation, fermer_sessions, hacher, normaliser_courriel,
    supprimer_jetons_inutilises,
)

LONGUEUR_MIN_MDP = 12


class ErreurCompte(Exception):
    """Erreur de gestion d'un compte (message destiné à l'opérateur)."""


def _trouver(bd: Session, courriel: str) -> Compte:
    compte = bd.execute(
        select(Compte).where(Compte.courriel == normaliser_courriel(courriel))
    ).scalar_one_or_none()
    if compte is None:
        raise ErreurCompte(f"Aucun compte pour {normaliser_courriel(courriel)}.")
    return compte


def lister(bd: Session, statut: str | None = None) -> list[Compte]:
    requete = select(Compte).order_by(Compte.cree_le, Compte.id)
    if statut:
        requete = requete.where(Compte.statut == statut)
    return list(bd.execute(requete).scalars())


def _decider(bd: Session, courriel: str, statut: str) -> Compte:
    compte = _trouver(bd, courriel)
    if compte.statut != "en_attente":
        raise ErreurCompte(f"Le compte {compte.courriel} n'est pas en attente (statut{NBSP}: {compte.statut}).")
    compte.statut = statut
    if statut == "actif":
        compte.valide_le = datetime.now(timezone.utc)
    bd.commit()
    return compte


DUREE_LIEN_ACCES = timedelta(hours=72)


def valider(bd: Session, courriel: str) -> Compte:
    """Active un compte en attente et envoie le lien (72 h) par lequel l'intéressé choisit son mot
    de passe : le demandeur n'en a pas encore, et ce lien prouve qu'il possède la boîte. L'échec
    d'envoi n'annule rien (l'intéressé peut alors utiliser « Mot de passe oublié »)."""
    compte = _decider(bd, courriel, "actif")
    jeton = creer_jeton_reinitialisation(bd, compte.id, DUREE_LIEN_ACCES)
    bd.commit()
    courriels.envoyer_sans_erreur(
        compte.courriel, "Votre accès à SahelPredict est ouvert",
        f"Bonjour {compte.nom},\n\nVotre demande d'accès à SahelPredict a été acceptée. "
        "Pour choisir votre mot de passe et vous connecter, ouvrez ce lien, valable 72 heures :"
        f"\n\n{reglages().url_web}/reinitialiser?jeton={jeton}\n\n"
        "Passé ce délai, utilisez « Mot de passe oublié » sur la page de connexion."
        "\n\nL'équipe SahelPredict\n",
    )
    return compte


def refuser(bd: Session, courriel: str) -> Compte:
    """Refuse une demande d'accès en attente et en informe l'intéressé."""
    compte = _decider(bd, courriel, "refuse")
    courriels.envoyer_sans_erreur(
        compte.courriel, "Votre demande d'accès à SahelPredict",
        f"Bonjour {compte.nom},\n\nAprès examen, votre demande d'accès à SahelPredict n'a pas "
        "pu être acceptée. Pour toute question, répondez à l'équipe qui vous a communiqué "
        "l'adresse de la plateforme.\n\nL'équipe SahelPredict\n",
    )
    return compte


def desactiver(bd: Session, courriel: str) -> Compte:
    """Désactive un compte et ferme immédiatement toutes ses sessions."""
    compte = _trouver(bd, courriel)
    compte.statut = "desactive"
    fermer_sessions(bd, compte.id)
    supprimer_jetons_inutilises(bd, compte.id)
    bd.commit()
    return compte


def creer(
    bd: Session, courriel: str, nom: str, organisation: str, fonction: str,
    mot_de_passe: str, admin: bool = False,
) -> Compte:
    """Crée directement un compte actif (administrateur si ``admin``)."""
    courriel = normaliser_courriel(courriel)
    if "@" not in courriel:
        raise ErreurCompte("Courriel invalide.")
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
    bd.commit()
    return compte


def _parseur() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="python -m taches.comptes", description=__doc__.splitlines()[0])
    sous = p.add_subparsers(dest="commande", required=True)
    liste = sous.add_parser("lister", help="Liste les comptes")
    liste.add_argument("--statut", choices=("en_attente", "actif", "refuse", "desactive"))
    for nom, aide in (("valider", "Active un compte en attente"),
                      ("refuser", "Refuse un compte en attente"),
                      ("desactiver", "Désactive un compte et ferme ses sessions")):
        sous.add_parser(nom, help=aide).add_argument("courriel")
    c = sous.add_parser("creer", help="Crée un compte actif")
    c.add_argument("courriel")
    c.add_argument("--nom", required=True)
    c.add_argument("--organisation", required=True)
    c.add_argument("--fonction", required=True)
    c.add_argument("--mot-de-passe", help=f"{LONGUEUR_MIN_MDP} caractères au moins ; "
                   "visible dans ps et l'historique, de préférence omis (saisie masquée)")
    c.add_argument("--admin", action="store_true", help="Rôle administrateur")
    return p


def main(argv: list[str] | None = None) -> int:
    args = _parseur().parse_args(argv)
    try:
        with SessionLocal() as bd:
            if args.commande == "lister":
                for c in lister(bd, args.statut):
                    print(f"{c.courriel}\t{c.statut}\t{c.role}\t{c.nom}\t{c.organisation}")
            elif args.commande == "creer":
                mdp = args.mot_de_passe
                if mdp is None:
                    mdp = getpass.getpass("Mot de passe : ")
                    if mdp != getpass.getpass("Confirmer le mot de passe : "):
                        raise ErreurCompte("Les deux saisies ne correspondent pas.")
                c = creer(bd, args.courriel, args.nom, args.organisation, args.fonction,
                          mdp, args.admin)
                print(f"Compte créé : {c.courriel} ({c.role}).")
            else:
                c = {"valider": valider, "refuser": refuser, "desactiver": desactiver}[args.commande](
                    bd, args.courriel)
                print(f"{c.courriel} : {c.statut}.")
    except ErreurCompte as e:
        print(f"Erreur : {e}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
