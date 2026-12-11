"""Noms d'affichage : source unique des libellés des céréales et des régions.

Les identifiants (``mais``, ``Boucle Du Mouhoun``) restent inchangés en base, dans les URLs et les
contraintes ; seuls l'API (champs ``*_libelle``), le PDF et les classeurs Excel affichent ces noms.
"""

CEREALES = {"mil": "mil", "sorgho": "sorgho", "mais": "maïs"}
REGIONS = {"Boucle Du Mouhoun": "Boucle du Mouhoun"}


def libelle_cereale(cereale: str) -> str:
    return CEREALES.get(cereale, cereale)


def libelle_region(region: str) -> str:
    return REGIONS.get(region, region)


ACTIONS_AUDIT = {
    "connexion_reussie": "Connexion réussie",
    "connexion_echouee": "Connexion échouée",
    "deconnexion_partout": "Déconnexion de tous les appareils",
    "demande_acces": "Demande d'accès",
    "compte_valide": "Compte validé",
    "compte_refuse": "Compte refusé",
    "compte_desactive": "Compte désactivé",
    "compte_reactive": "Compte réactivé",
    "role_change": "Rôle modifié",
    "compte_supprime": "Compte supprimé",
    "mot_de_passe_reinitialise": "Mot de passe réinitialisé",
    "preparation_lancee": "Préparation lancée",
    "publication_publiee": "Publication publiée",
    "publication_abandonnee": "Publication abandonnée",
}

STATUTS_COMPTE = {"en_attente": "En attente", "actif": "Actif", "refuse": "Refusé", "desactive": "Désactivé"}
ROLES = {"utilisateur": "Utilisateur", "administrateur": "Administrateur"}
