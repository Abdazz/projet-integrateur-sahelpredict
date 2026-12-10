"""Modèles de la base : comptes, prix, publications, prévisions, sélections."""
from datetime import datetime

from sqlalchemy import (
    Boolean, CheckConstraint, DateTime, Float, ForeignKey, Index,
    Integer, String, Text, UniqueConstraint, func,
)
from sqlalchemy.orm import Mapped, mapped_column

from .db import Base

CEREALES = ("mil", "sorgho", "mais")


def _dans(colonne: str, valeurs: tuple[str, ...]) -> str:
    """Expression CHECK « colonne IN (...) »."""
    liste = ", ".join(f"'{v}'" for v in valeurs)
    return f"{colonne} IN ({liste})"


def _horodatage() -> Mapped[datetime]:
    return mapped_column(DateTime(timezone=True), server_default=func.now())


class Compte(Base):
    __tablename__ = "comptes"
    __table_args__ = (
        CheckConstraint(_dans("role", ("utilisateur", "administrateur")), name="ck_comptes_role"),
        CheckConstraint(
            _dans("statut", ("en_attente", "actif", "refuse", "desactive")),
            name="ck_comptes_statut",
        ),
        CheckConstraint(_dans("theme", ("systeme", "clair", "sombre")), name="ck_comptes_theme"),
        CheckConstraint("courriel = lower(courriel)", name="ck_comptes_courriel_minuscules"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    courriel: Mapped[str] = mapped_column(String(254), unique=True)
    nom: Mapped[str] = mapped_column(String(200))
    organisation: Mapped[str] = mapped_column(String(200))
    fonction: Mapped[str] = mapped_column(String(200))
    motif: Mapped[str] = mapped_column(Text)
    hash_mdp: Mapped[str] = mapped_column(String(255))
    role: Mapped[str] = mapped_column(String(20), default="utilisateur")
    statut: Mapped[str] = mapped_column(String(20), default="en_attente")
    theme: Mapped[str] = mapped_column(String(10), default="systeme", server_default="systeme")
    cree_le: Mapped[datetime] = _horodatage()
    valide_le: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    suppression_demandee_le: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class SessionCompte(Base):
    __tablename__ = "sessions"
    __table_args__ = (Index("ix_sessions_compte_id", "compte_id"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    compte_id: Mapped[int] = mapped_column(ForeignKey("comptes.id", ondelete="CASCADE"))
    empreinte_jeton: Mapped[str] = mapped_column(String(64), unique=True)  # SHA-256 hexadécimal
    cree_le: Mapped[datetime] = _horodatage()
    expire_le: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class JetonReinitialisation(Base):
    __tablename__ = "jetons_reinitialisation"

    id: Mapped[int] = mapped_column(primary_key=True)
    compte_id: Mapped[int] = mapped_column(ForeignKey("comptes.id", ondelete="CASCADE"))
    empreinte: Mapped[str] = mapped_column(String(64), unique=True)
    expire_le: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    utilise_le: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class Tentative(Base):
    __tablename__ = "tentatives"
    __table_args__ = (
        CheckConstraint(
            _dans("type", ("connexion", "demande_acces", "mot_de_passe_oublie")),
            name="ck_tentatives_type",
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    type: Mapped[str] = mapped_column(String(30))
    courriel: Mapped[str | None] = mapped_column(String(254))
    ip: Mapped[str] = mapped_column(String(45))
    reussie: Mapped[bool] = mapped_column(Boolean, default=False)
    le: Mapped[datetime] = _horodatage()


class Marche(Base):
    __tablename__ = "marches"

    market_id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=False)
    nom: Mapped[str] = mapped_column(String(200))
    region: Mapped[str] = mapped_column(String(100))
    latitude: Mapped[float] = mapped_column(Float)
    longitude: Mapped[float] = mapped_column(Float)


class Prix(Base):
    __tablename__ = "prix"
    __table_args__ = (
        CheckConstraint(_dans("cereale", CEREALES), name="ck_prix_cereale"),
        Index("ix_prix_marche_cereale", "market_id", "cereale"),
    )

    market_id: Mapped[int] = mapped_column(ForeignKey("marches.market_id"), primary_key=True)
    cereale: Mapped[str] = mapped_column(String(10), primary_key=True)
    mois: Mapped[str] = mapped_column(String(7), primary_key=True)  # AAAA-MM
    prix_brut: Mapped[float | None] = mapped_column(Float)
    prix: Mapped[float | None] = mapped_column(Float)
    fige: Mapped[bool] = mapped_column(Boolean, default=False)
    suspect: Mapped[bool] = mapped_column(Boolean, default=False)
    interpole: Mapped[bool] = mapped_column(Boolean, default=False)
    charge_le: Mapped[datetime] = _horodatage()


class Publication(Base):
    __tablename__ = "publications"
    __table_args__ = (
        CheckConstraint(_dans("source", ("archive", "calcul")), name="ck_publications_source"),
        CheckConstraint(_dans("methode", ("modele", "naive")), name="ck_publications_methode"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    publiee_le: Mapped[datetime] = _horodatage()
    source: Mapped[str] = mapped_column(String(10))
    methode: Mapped[str] = mapped_column(String(10))
    mois_origine: Mapped[str] = mapped_column(String(7))
    version_modele: Mapped[str | None] = mapped_column(String(50))
    commit: Mapped[str | None] = mapped_column(String(40))
    empreinte_modele: Mapped[str | None] = mapped_column(String(64))
    empreinte_donnees: Mapped[str | None] = mapped_column(String(64))
    fichier_source: Mapped[str | None] = mapped_column(String(300))


class Prevision(Base):
    __tablename__ = "previsions"
    __table_args__ = (
        CheckConstraint(_dans("cereale", CEREALES), name="ck_previsions_cereale"),
        Index("ix_previsions_publication_id", "publication_id"),
    )

    publication_id: Mapped[int] = mapped_column(
        ForeignKey("publications.id", ondelete="CASCADE"), primary_key=True
    )
    market_id: Mapped[int] = mapped_column(ForeignKey("marches.market_id"), primary_key=True)
    cereale: Mapped[str] = mapped_column(String(10), primary_key=True)
    horizon: Mapped[int] = mapped_column(Integer, primary_key=True)
    mois_cible: Mapped[str] = mapped_column(String(7))
    dernier_prix: Mapped[float] = mapped_column(Float)
    prevision: Mapped[float] = mapped_column(Float)
    borne_basse: Mapped[float | None] = mapped_column(Float)
    borne_haute: Mapped[float | None] = mapped_column(Float)
    variation_prevue: Mapped[float | None] = mapped_column(Float)
    alerte: Mapped[bool | None] = mapped_column(Boolean)
    naive_corrigee: Mapped[float | None] = mapped_column(Float)
    naive: Mapped[float] = mapped_column(Float)


class Selection(Base):
    __tablename__ = "selections"
    __table_args__ = (
        CheckConstraint(_dans("cereale", CEREALES), name="ck_selections_cereale"),
        UniqueConstraint(
            "compte_id", "mois_reunion", "market_id", "cereale", name="uq_selections_element"
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    compte_id: Mapped[int] = mapped_column(ForeignKey("comptes.id", ondelete="CASCADE"))
    mois_reunion: Mapped[str] = mapped_column(String(7))
    market_id: Mapped[int] = mapped_column(ForeignKey("marches.market_id"))
    cereale: Mapped[str] = mapped_column(String(10))
    note: Mapped[str] = mapped_column(String(500), default="", server_default="")
    ajoutee_le: Mapped[datetime] = _horodatage()
