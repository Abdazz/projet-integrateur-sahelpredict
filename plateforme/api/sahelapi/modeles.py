"""Modèles de la base : comptes, prix, publications, prévisions, sélections."""
from datetime import datetime

from sqlalchemy import (
    BigInteger, Boolean, CheckConstraint, DateTime, Float, ForeignKey, Index,
    Integer, String, Text, UniqueConstraint, func, text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.types import TypeDecorator
from sqlalchemy.orm import Mapped, mapped_column

from .db import Base

CEREALES = ("mil", "sorgho", "mais")
STATUTS_PUBLICATION = ("brouillon", "publiee", "abandonnee")
STATUTS_NOTIFICATION = ("en_attente", "envoyee", "echec", "ignoree")
STATUTS_TRAVAIL = ("en_cours", "termine", "echec")
# Routes publiques dont les tentatives sont limitées (« desabonnement » : migration 0006).
TYPES_TENTATIVE = ("connexion", "demande_acces", "mot_de_passe_oublie", "desabonnement")
ACTIONS_JOURNAL = (
    "connexion_reussie", "connexion_echouee", "deconnexion_partout", "demande_acces", "compte_valide",
    "compte_refuse", "compte_desactive", "compte_reactive", "role_change", "compte_supprime",
    "mot_de_passe_reinitialise", "preparation_lancee", "publication_publiee", "publication_abandonnee",
    # Mise en ligne (migration 0008) : comptes sur invitation et liens d'accès créés en ligne de commande.
    "compte_invite", "lien_acces_cree",
)


def _dans(colonne: str, valeurs: tuple[str, ...]) -> str:
    """Expression CHECK « colonne IN (...) »."""
    liste = ", ".join(f"'{v}'" for v in valeurs)
    return f"{colonne} IN ({liste})"


# Les migrations utilisent volontairement un simple DateTime(timezone=True) : ce type ne change que le comportement ORM.
class HorodatageNullable(TypeDecorator):
    """Horodatage dont ``None`` est écrit comme NULL même si la colonne a un défaut serveur.

    Par défaut, l'ORM omet une valeur ``None`` pour laisser jouer le défaut serveur ; or un brouillon
    doit avoir ``publiee_le`` nul malgré le défaut ``now()`` conservé pour les publications publiées.
    """

    impl = DateTime(timezone=True)
    cache_ok = True
    should_evaluate_none = True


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
    # Désactivée par défaut : consentement explicite aux courriels de publication.
    notifications_publication: Mapped[bool] = mapped_column(
        Boolean, default=False, server_default=text("false"))
    # Preuve du consentement : date (UTC) de l'activation, nulle tant que la préférence est fausse.
    notifications_activees_le: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    cree_le: Mapped[datetime] = _horodatage()
    valide_le: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    suppression_demandee_le: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    motif_refus: Mapped[str | None] = mapped_column(String(500))
    refuse_le: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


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
        Index("ix_tentatives_le", "le"),
        CheckConstraint(
            _dans("type", TYPES_TENTATIVE),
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


class RevisionPrix(Base):
    """Révision d'un prix non nul déjà chargé : conserve la valeur et la date de chargement d'avant,
    pour que le bandeau d'une réunion passée reste exactement gelé."""
    __tablename__ = "revisions_prix"
    __table_args__ = (Index("ix_revisions_prix_cle", "market_id", "cereale", "mois"),)

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    market_id: Mapped[int] = mapped_column(Integer)
    cereale: Mapped[str] = mapped_column(String(10))
    mois: Mapped[str] = mapped_column(String(7))
    ancien_prix: Mapped[float | None] = mapped_column(Float)
    ancien_charge_le: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    nouveau_prix: Mapped[float | None] = mapped_column(Float)
    revise_le: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class Publication(Base):
    __tablename__ = "publications"
    __table_args__ = (
        CheckConstraint(_dans("source", ("archive", "calcul")), name="ck_publications_source"),
        CheckConstraint(_dans("methode", ("modele", "naive")), name="ck_publications_methode"),
        CheckConstraint(_dans("statut", STATUTS_PUBLICATION), name="ck_publications_statut"),
        CheckConstraint("(statut = 'publiee') = (publiee_le IS NOT NULL)",
                        name="ck_publications_publiee_datee"),
        Index("uq_publications_un_brouillon", "statut", unique=True,
              postgresql_where=text("statut = 'brouillon'")),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    statut: Mapped[str] = mapped_column(String(12), default="publiee", server_default="publiee")
    cree_le: Mapped[datetime] = _horodatage()
    # Nulle tant que la publication n'est pas publiée (brouillon, abandonnée) ; la CHECK le garantit.
    publiee_le: Mapped[datetime | None] = mapped_column(HorodatageNullable(), server_default=func.now())
    auteur_id: Mapped[int | None] = mapped_column(ForeignKey("comptes.id", ondelete="SET NULL"))
    publiee_par: Mapped[int | None] = mapped_column(ForeignKey("comptes.id", ondelete="SET NULL"))
    abandonnee_le: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    source: Mapped[str] = mapped_column(String(10))
    methode: Mapped[str] = mapped_column(String(10))
    mois_origine: Mapped[str] = mapped_column(String(7))
    version_modele: Mapped[str | None] = mapped_column(String(50))
    commit: Mapped[str | None] = mapped_column(String(40))
    empreinte_modele: Mapped[str | None] = mapped_column(String(64))
    empreinte_donnees: Mapped[str | None] = mapped_column(String(64))
    fichier_source: Mapped[str | None] = mapped_column(String(300))

    @classmethod
    def visible(cls):
        """Condition de lecture des analystes : seules les publications publiées sont visibles."""
        return cls.statut == "publiee"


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


class Favori(Base):
    """Marché suivi par un compte (les trois céréales) ; supprimé avec le compte."""
    __tablename__ = "favoris"

    compte_id: Mapped[int] = mapped_column(ForeignKey("comptes.id", ondelete="CASCADE"), primary_key=True)
    market_id: Mapped[int] = mapped_column(ForeignKey("marches.market_id"), primary_key=True)
    cree_le: Mapped[datetime] = _horodatage()


class Notification(Base):
    """Journal d'envoi du courriel de publication (jamais le contenu du courriel)."""
    __tablename__ = "notifications"
    __table_args__ = (
        CheckConstraint(_dans("statut", STATUTS_NOTIFICATION), name="ck_notifications_statut"),
        UniqueConstraint("publication_id", "compte_id", name="uq_notifications_publication_compte"),
        Index("ix_notifications_compte_id", "compte_id"),
        Index("ix_notifications_statut", "statut"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    publication_id: Mapped[int] = mapped_column(ForeignKey("publications.id"))
    compte_id: Mapped[int] = mapped_column(ForeignKey("comptes.id", ondelete="CASCADE"))
    statut: Mapped[str] = mapped_column(String(12), default="en_attente", server_default="en_attente")
    tentatives: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    cree_le: Mapped[datetime] = _horodatage()
    envoyee_le: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    erreur: Mapped[str | None] = mapped_column(String(100))
    hash_jeton: Mapped[str | None] = mapped_column(String(64), unique=True)  # SHA-256 du jeton de désabonnement


class Travail(Base):
    __tablename__ = "travaux"
    __table_args__ = (
        CheckConstraint(_dans("type", ("preparation_publication",)), name="ck_travaux_type"),
        CheckConstraint(_dans("statut", STATUTS_TRAVAIL), name="ck_travaux_statut"),
        CheckConstraint(_dans("source", ("hdx", "fichier")), name="ck_travaux_source"),
        Index("uq_travaux_un_en_cours", "type", unique=True, postgresql_where=text("statut = 'en_cours'")),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    type: Mapped[str] = mapped_column(String(30))
    statut: Mapped[str] = mapped_column(String(10))
    source: Mapped[str] = mapped_column(String(10))
    etapes: Mapped[list] = mapped_column(JSONB, default=list, server_default=text("'[]'::jsonb"))
    cree_par: Mapped[int | None] = mapped_column(ForeignKey("comptes.id", ondelete="SET NULL"))
    debut: Mapped[datetime] = _horodatage()
    fin: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    publication_id: Mapped[int | None] = mapped_column(ForeignKey("publications.id", ondelete="SET NULL"))
    dossier: Mapped[str | None] = mapped_column(Text)  # chemin relatif à la racine du dépôt


class EntreeJournal(Base):
    __tablename__ = "journal_audit"
    __table_args__ = (
        CheckConstraint(_dans("action", ACTIONS_JOURNAL), name="ck_journal_audit_action"),
        Index("ix_journal_audit_le", "le"),
        Index("ix_journal_audit_action_le", "action", "le"),
        Index("ix_journal_audit_acteur_id", "acteur_id"),
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    le: Mapped[datetime] = _horodatage()
    # Sans clé étrangère (P5) : l'identifiant survit à la suppression du compte.
    acteur_id: Mapped[int | None] = mapped_column(Integer)
    action: Mapped[str] = mapped_column(String(40))
    cible: Mapped[str | None] = mapped_column(String(100))
    details: Mapped[dict] = mapped_column(JSONB, default=dict, server_default=text("'{}'::jsonb"))
    ip: Mapped[str | None] = mapped_column(String(45))
