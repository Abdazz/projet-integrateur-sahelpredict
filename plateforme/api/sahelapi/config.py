"""Réglages de l'API, lus dans l'environnement (préfixe SAHELPREDICT_).

En production (``SAHELPREDICT_ENVIRONNEMENT=production``), des réglages incomplets ou dangereux empêchent le
démarrage : le message nomme chaque variable fautive, sans jamais reprendre une valeur lue (les messages de
validation ne contiennent pas les entrées, qui peuvent porter un mot de passe).

Courriels : ``SAHELPREDICT_SMTP_HOTE`` vide (ou absent en production) les désactive (``courriels_actifs``
faux) ; en développement, son absence garde le serveur local ``localhost:1025`` en clair (Mailpit).
"""
import ipaddress
from email.utils import parseaddr
from functools import lru_cache
from pathlib import Path
from typing import Literal
from urllib.parse import urlsplit

from pydantic import SecretStr, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

# Hôtes qui désignent la machine locale dans une adresse web (comparaison exacte avec ``urlsplit().hostname``,
# déjà en minuscules et sans crochets pour IPv6).
HOTES_WEB_LOCAUX = ("localhost", "127.0.0.1", "::1")
# Fragment des identifiants de base de la pile de démonstration (utilisateur et mot de passe « sahelpredict »).
IDENTIFIANTS_DEVELOPPEMENT = ":sahelpredict@"


def hote_web_local(adresse: str) -> bool:
    """Vrai si l'hôte de ``adresse`` (analysée, pas cherchée comme sous-chaîne) est la machine locale, ou si
    l'adresse est inexploitable (mal formée ou sans hôte) : dans le doute, l'adresse est refusée.

    Locaux : ``localhost`` et ses sous-domaines (point final ignoré), toute adresse IP de bouclage
    (``127.0.0.0/8``, ``::1``, y compris ``::ffff:127.0.0.1``) et les adresses non spécifiées (``0.0.0.0``,
    ``::``).
    """
    try:
        hote = urlsplit(adresse.strip()).hostname
    except ValueError:
        return True
    if not hote:
        return True
    hote = hote.rstrip(".")
    if hote in HOTES_WEB_LOCAUX or hote.endswith(".localhost"):
        return True
    try:
        ip = ipaddress.ip_address(hote)
    except ValueError:
        return False  # nom de domaine
    if isinstance(ip, ipaddress.IPv6Address) and ip.ipv4_mapped is not None:
        ip = ip.ipv4_mapped
    return ip.is_loopback or ip.is_unspecified


def domaine_courriel(adresse: str) -> str:
    """Domaine d'une adresse, éventuellement accompagnée d'un nom (« Nom <a@b.org> » donne « b.org »)."""
    return parseaddr(adresse)[1].rpartition("@")[2].strip().lower()


class Reglages(BaseSettings):
    # hide_input_in_errors : une erreur de validation n'affiche jamais les valeurs lues (mots de passe).
    model_config = SettingsConfigDict(env_prefix="SAHELPREDICT_", extra="ignore", hide_input_in_errors=True)

    environnement: Literal["developpement", "production"] = "developpement"
    database_url: str
    origine_web: str = "http://localhost:3000"
    cookie_securise: bool = True
    duree_session_heures: int = 168
    # None : courriels désactivés. Non fourni en développement : « localhost » (fixé après validation).
    smtp_hote: str | None = None
    smtp_port: int = 1025
    smtp_utilisateur: str | None = None
    smtp_mot_de_passe: SecretStr | None = None
    # Non fourni : déduit du port (465 : tls ; 587 : starttls ; autre : aucune).
    smtp_securite: Literal["aucune", "starttls", "tls"] | None = None
    courriel_expediteur: str = "SahelPredict <ne-pas-repondre@sahelpredict.local>"
    url_web: str = "http://localhost:3000"
    # Formulaire public de demande d'accès (fermé en production tant que la formalité ARCOD n'est pas faite).
    demande_acces_ouverte: bool = True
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

    @field_validator("smtp_hote", "smtp_utilisateur", "smtp_mot_de_passe", "smtp_securite", mode="before")
    @classmethod
    def _vide_comme_absent(cls, valeur):
        """Une variable vide (``SAHELPREDICT_SMTP_HOTE=``) vaut « non renseignée »."""
        if isinstance(valeur, str) and not valeur.strip():
            return None
        return valeur

    @field_validator("smtp_hote")
    @classmethod
    def _hote_sans_espaces(cls, valeur: str | None) -> str | None:
        return valeur.strip() if valeur is not None else None

    @model_validator(mode="after")
    def _completer(self) -> "Reglages":
        if self.dossier_travail is None:
            self.dossier_travail = self.racine_depot / "plateforme" / "donnees" / "travail"
        elif not self.dossier_travail.is_absolute():
            self.dossier_travail = self.racine_depot / self.dossier_travail
        if self.environnement == "developpement" and "smtp_hote" not in self.model_fields_set:
            self.smtp_hote = "localhost"  # comportement de la démonstration locale, inchangé
        if self.smtp_securite is None:
            self.smtp_securite = {465: "tls", 587: "starttls"}.get(self.smtp_port, "aucune")
        if self.environnement == "production":
            self._controler_production()
        return self

    def _controler_production(self) -> None:
        """Lève ``ValueError`` en nommant chaque variable fautive (jamais sa valeur)."""
        fautes: list[str] = []
        if not self.cookie_securise:
            fautes.append("SAHELPREDICT_COOKIE_SECURISE doit valoir true (cookie de session réservé à HTTPS).")
        for variable, adresse in (("SAHELPREDICT_ORIGINE_WEB", self.origine_web),
                                  ("SAHELPREDICT_URL_WEB", self.url_web)):
            if not adresse.strip().lower().startswith("https://") or hote_web_local(adresse):
                fautes.append(f"{variable} doit être une adresse https:// publique (ni localhost ni 127.0.0.1).")
        if IDENTIFIANTS_DEVELOPPEMENT in self.database_url:
            fautes.append("SAHELPREDICT_DATABASE_URL utilise le mot de passe de développement.")
        if self.smtp_hote is not None:
            if self.smtp_securite not in ("starttls", "tls"):
                fautes.append("SAHELPREDICT_SMTP_SECURITE doit valoir starttls ou tls (sinon déduite de "
                              "SAHELPREDICT_SMTP_PORT, 587 pour starttls et 465 pour tls).")
            if self.smtp_utilisateur is None:
                fautes.append("SAHELPREDICT_SMTP_UTILISATEUR est requis quand SAHELPREDICT_SMTP_HOTE est fourni.")
            if self.smtp_mot_de_passe is None:
                fautes.append("SAHELPREDICT_SMTP_MOT_DE_PASSE est requis quand SAHELPREDICT_SMTP_HOTE est fourni.")
            domaine = domaine_courriel(self.courriel_expediteur)
            if not domaine or domaine.endswith(".local"):
                fautes.append("SAHELPREDICT_COURRIEL_EXPEDITEUR doit porter un domaine réel (pas .local).")
        if fautes:
            raise ValueError("Réglages de production refusés. " + " ".join(fautes))

    @property
    def courriels_actifs(self) -> bool:
        """Faux tant qu'aucun serveur SMTP n'est configuré : aucun envoi n'est tenté."""
        return self.smtp_hote is not None


@lru_cache
def reglages() -> Reglages:
    return Reglages()
