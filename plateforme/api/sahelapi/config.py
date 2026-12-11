"""Réglages de l'API, lus dans l'environnement (préfixe SAHELPREDICT_)."""
from functools import lru_cache
from pathlib import Path

from pydantic import field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Reglages(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="SAHELPREDICT_", extra="ignore")

    database_url: str
    origine_web: str = "http://localhost:3000"
    cookie_securise: bool = True
    duree_session_heures: int = 168
    smtp_hote: str = "localhost"
    smtp_port: int = 1025
    courriel_expediteur: str = "SahelPredict <ne-pas-repondre@sahelpredict.local>"
    url_web: str = "http://localhost:3000"
    # plateforme/api/sahelapi/config.py -> racine du dépôt = parents[3]
    racine_depot: Path = Path(__file__).resolve().parents[3]
    # Dossier des préparations de publication (un sous-dossier par travail, ignoré par Git).
    # Défaut : racine_depot / "plateforme/donnees/travail" (fixé après lecture de racine_depot) ;
    # un chemin relatif (SAHELPREDICT_DOSSIER_TRAVAIL) est pris relativement à racine_depot, pas au
    # dossier courant : toujours absolu et jamais None après la validation.
    dossier_travail: Path | None = None

    @field_validator("url_web")
    @classmethod
    def _url_web_sans_barre_finale(cls, valeur: str) -> str:
        """« https://exemple.org/ » devient « https://exemple.org » : les liens s'écrivent « {url_web}/chemin »."""
        return valeur.rstrip("/")

    @model_validator(mode="after")
    def _dossier_travail_absolu(self) -> "Reglages":
        if self.dossier_travail is None:
            self.dossier_travail = self.racine_depot / "plateforme" / "donnees" / "travail"
        elif not self.dossier_travail.is_absolute():
            self.dossier_travail = self.racine_depot / self.dossier_travail
        return self


@lru_cache
def reglages() -> Reglages:
    return Reglages()
