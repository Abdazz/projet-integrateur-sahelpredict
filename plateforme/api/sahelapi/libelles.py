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
    "compte_invite": "Compte créé sur invitation",
    "lien_acces_cree": "Lien d'accès créé",
}

STATUTS_COMPTE = {"en_attente": "En attente", "actif": "Actif", "refuse": "Refusé", "desactive": "Désactivé"}
ROLES = {"utilisateur": "Utilisateur", "administrateur": "Administrateur"}

# Contrôles de qualité de la publication mensuelle (taches/controles_qualite.py).
NIVEAUX_CONTROLE = {"ok": "Conforme", "attention": "À examiner", "bloquant": "Bloquant"}
CONTROLES = {
    "nouveau_mois": "Nouveau mois de données",
    "marches_retenus": "Marchés retenus présents",
    "valeurs_figees": "Nouvelles valeurs figées",
    "sans_prix": "Marchés sans prix récent",
    "retard": "Retard de publication",
    "derive": "Dérive des entrées",
    "revisions": "Prix révisés",
    "selection_actuelle": "Critères de sélection",
}

# Étapes d'une préparation de publication (taches/preparer_publication.py), dans l'ordre.
ETAPES = {
    "telechargement": "Télécharger les données du PAM",
    "nettoyage": "Nettoyer",
    "controles": "Contrôler la qualité",
    "calcul": "Calculer les prévisions",
    "relecture": "Relecture par l'administrateur",
    "publication": "Publication",
}
STATUTS_ETAPE = {"a_faire": "À faire", "en_cours": "En cours", "ok": "Terminée", "echec": "Échec",
                 "ignoree": "Ignorée"}

# Publications et travaux de préparation (tâche 7).
STATUTS_PUBLICATION = {"brouillon": "Brouillon", "publiee": "Publiée", "abandonnee": "Abandonnée"}
STATUTS_TRAVAIL = {"en_cours": "En cours", "termine": "Terminé", "echec": "Échec"}
SOURCES_TRAVAIL = {"hdx": "Téléchargement depuis HDX", "fichier": "Fichier déposé"}
SOURCES_PUBLICATION = {"archive": "Archive", "calcul": "Calcul"}
METHODES_PUBLICATION = {"modele": "Modèle", "naive": "Naïve"}

# Décompte des courriels de la dernière publication (vue d'ensemble de l'administration), dans l'ordre.
DECOMPTE_NOTIFICATIONS = {"envoyees": "Envoyés", "en_attente": "En attente", "echec": "En échec",
                          "ignorees": "Ignorés"}
