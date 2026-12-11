"""Tâches d'exploitation de la plateforme (à lancer depuis plateforme/ : python -m taches.<nom>)."""
import sys
from pathlib import Path

# Rend importables sahelapi (plateforme/api) et predire (src/ du dépôt) quand une tâche
# est lancée depuis plateforme/. Insertion idempotente.
_RACINE = Path(__file__).resolve().parents[2]
for _dossier in (_RACINE / "plateforme" / "api", _RACINE / "src"):
    if str(_dossier) not in sys.path:
        sys.path.insert(0, str(_dossier))
