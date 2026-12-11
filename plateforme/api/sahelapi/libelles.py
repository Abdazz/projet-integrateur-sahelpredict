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
