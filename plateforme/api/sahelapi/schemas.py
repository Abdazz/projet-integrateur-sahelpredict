"""Schémas d'entrée et de sortie de l'API."""
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, field_validator

LONGUEUR_MIN_MDP = 12

# Texte obligatoire : espaces de bord retirés, jamais vide.
Texte200 = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)]
MotDePasse = Annotated[str, StringConstraints(min_length=LONGUEUR_MIN_MDP, max_length=1024)]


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


class DemandeAccesEntree(BaseModel):
    nom: Texte200
    organisation: Texte200
    fonction: Texte200
    courriel: Annotated[str, StringConstraints(strip_whitespace=True, min_length=3, max_length=254)]
    motif: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=2000)]
    mot_de_passe: MotDePasse

    @field_validator("courriel")
    @classmethod
    def _courriel_plausible(cls, v: str) -> str:
        local, arobase, domaine = v.rpartition("@")
        if not (local and arobase and "." in domaine and " " not in v):
            raise ValueError("courriel invalide")
        return v


class MessageSortie(BaseModel):
    message: str


class OubliEntree(BaseModel):
    courriel: str = Field(max_length=254)


class ReinitialisationEntree(BaseModel):
    jeton: str = Field(min_length=1, max_length=200)
    mot_de_passe: MotDePasse


class ProfilEntree(BaseModel):
    """Champs modifiables du profil ; les champs absents ou nuls restent inchangés."""

    nom: Texte200 | None = None
    organisation: Texte200 | None = None
    fonction: Texte200 | None = None
    theme: Literal["systeme", "clair", "sombre"] | None = None


class ChangementMotDePasseEntree(BaseModel):
    actuel: str = Field(max_length=1024)
    nouveau: MotDePasse
