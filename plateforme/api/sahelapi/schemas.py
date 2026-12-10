"""Schémas d'entrée et de sortie de l'API."""
from pydantic import BaseModel, ConfigDict, Field


class ConnexionEntree(BaseModel):
    courriel: str = Field(max_length=254)
    mot_de_passe: str = Field(max_length=1024)


class CompteSortie(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    courriel: str
    nom: str
    organisation: str
    fonction: str
    role: str
    theme: str
