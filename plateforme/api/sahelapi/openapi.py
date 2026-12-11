"""Écrit le contrat OpenAPI de l'API (consommé pour générer le client TypeScript).

Exécution : ``python -m sahelapi.openapi`` depuis plateforme/api. Sortie déterministe
(clés triées, indentation de 2, saut de ligne final) pour que le test de contrat soit stable.
"""
import json
import os
from pathlib import Path

CHEMIN = Path(__file__).resolve().parent.parent / "openapi.json"


def ecrire(chemin: Path = CHEMIN) -> Path:
    # Le contrat ne dépend pas de la base : une URL factice suffit si rien n'est configuré.
    os.environ.setdefault("SAHELPREDICT_DATABASE_URL", "postgresql+psycopg://contrat:contrat@localhost/contrat")
    from .app import creer_app

    contrat = creer_app().openapi()
    chemin.write_text(
        json.dumps(contrat, indent=2, sort_keys=True, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    return chemin


if __name__ == "__main__":
    print(f"Contrat écrit : {ecrire()}")
