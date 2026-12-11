"""Gestion des comptes en ligne de commande.

Exécution (depuis plateforme/) : ``python -m taches.comptes lister|valider|refuser|desactiver|reactiver|role|supprimer|creer ...``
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

from sqlalchemy.orm import Session

from sahelapi import gestion_comptes
from sahelapi.db import SessionLocal
from sahelapi.gestion_comptes import LONGUEUR_MIN_MDP, ErreurCompte  # noqa: F401 (même objet que l'API)
from sahelapi.modeles import Compte


def lister(bd: Session, statut: str | None = None) -> list[Compte]:
    return gestion_comptes.lister(bd, statut)


def valider(bd: Session, courriel: str) -> Compte:
    """Active un compte en attente et envoie le lien (72 h) pour choisir son mot de passe."""
    return gestion_comptes.valider(bd, gestion_comptes.trouver(bd, courriel))


def refuser(bd: Session, courriel: str, motif: str = "") -> Compte:
    """Refuse une demande d'accès en attente et en informe l'intéressé."""
    return gestion_comptes.refuser(bd, gestion_comptes.trouver(bd, courriel), motif)


def desactiver(bd: Session, courriel: str) -> Compte:
    """Désactive un compte actif et ferme immédiatement toutes ses sessions."""
    return gestion_comptes.desactiver(bd, gestion_comptes.trouver(bd, courriel))


def reactiver(bd: Session, courriel: str) -> Compte:
    return gestion_comptes.reactiver(bd, gestion_comptes.trouver(bd, courriel))


def changer_role(bd: Session, courriel: str, role: str) -> Compte:
    return gestion_comptes.changer_role(bd, gestion_comptes.trouver(bd, courriel), role)


def supprimer(bd: Session, courriel: str) -> int:
    return gestion_comptes.supprimer(bd, gestion_comptes.trouver(bd, courriel))


def creer(
    bd: Session, courriel: str, nom: str, organisation: str, fonction: str,
    mot_de_passe: str, admin: bool = False,
) -> Compte:
    """Crée directement un compte actif (administrateur si ``admin``)."""
    return gestion_comptes.creer(bd, courriel, nom, organisation, fonction, mot_de_passe, admin)


def _parseur() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="python -m taches.comptes", description=__doc__.splitlines()[0])
    sous = p.add_subparsers(dest="commande", required=True)
    liste = sous.add_parser("lister", help="Liste les comptes")
    liste.add_argument("--statut", choices=("en_attente", "actif", "refuse", "desactive"))
    for nom, aide in (("valider", "Active un compte en attente"),
                      ("desactiver", "Désactive un compte et ferme ses sessions"),
                      ("reactiver", "Réactive un compte désactivé"),
                      ("supprimer", "Supprime un compte refusé, désactivé ou dont la suppression est demandée")):
        sous.add_parser(nom, help=aide).add_argument("courriel")
    r = sous.add_parser("refuser", help="Refuse un compte en attente")
    r.add_argument("courriel")
    r.add_argument("--motif", default="", help="Motif du refus (500 caractères au plus), repris dans le courriel")
    ro = sous.add_parser("role", help="Change le rôle d'un compte")
    ro.add_argument("courriel")
    ro.add_argument("role", choices=gestion_comptes.ROLES)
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
            elif args.commande == "supprimer":
                gestion_comptes.supprimer(bd, gestion_comptes.trouver(bd, args.courriel))
                print(f"{args.courriel} : supprimé.")
            elif args.commande == "role":
                c = changer_role(bd, args.courriel, args.role)
                print(f"{c.courriel} : {c.role}.")
            elif args.commande == "refuser":
                c = refuser(bd, args.courriel, args.motif)
                print(f"{c.courriel} : {c.statut}.")
            else:
                c = {"valider": valider, "desactiver": desactiver, "reactiver": reactiver}[args.commande](
                    bd, args.courriel)
                print(f"{c.courriel} : {c.statut}.")
    except ErreurCompte as e:
        print(f"Erreur : {e}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
