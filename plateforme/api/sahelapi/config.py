"""Réglages de l'API, lus dans l'environnement (préfixe SAHELPREDICT_)."""
from functools import lru_cache
from pathlib import Path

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


@lru_cache
def reglages() -> Reglages:
    return Reglages()
