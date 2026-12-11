"""Schémas d'entrée et de sortie de l'API."""
from datetime import datetime
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, computed_field, field_validator
from pydantic_core import PydanticCustomError

from . import libelles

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
    notifications_publication: bool


def courriel_plausible(v: str) -> str:
    """Contrôle minimal d'un courriel (partie locale, « @ », domaine avec un point, sans espace).

    Lève ``ValueError`` si le courriel est invalide ; renvoie la valeur inchangée sinon.
    """
    local, arobase, domaine = v.rpartition("@")
    if not (local and arobase and "." in domaine and " " not in v):
        raise ValueError("courriel invalide")
    return v


class DemandeAccesEntree(BaseModel):
    nom: Texte200
    organisation: Texte200
    fonction: Texte200
    courriel: Annotated[str, StringConstraints(strip_whitespace=True, min_length=3, max_length=254)]
    motif: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=2000)]

    @field_validator("courriel")
    @classmethod
    def _courriel_plausible(cls, v: str) -> str:
        return courriel_plausible(v)


class FavoriSortie(BaseModel):
    market_id: int
    marche: str
    region: str
    region_libelle: str
    cree_le: datetime


class MessageSortie(BaseModel):
    message: str


class ConfigurationSortie(BaseModel):
    """État public de la plateforme (sans session), lu par les pages d'accès avant d'afficher un formulaire.

    Les messages sont nuls quand la fonction correspondante est en service."""

    demande_acces_ouverte: bool
    courriels_actifs: bool
    message_demande_fermee: str | None
    message_courriels_desactives: str | None


class OubliEntree(BaseModel):
    courriel: str = Field(max_length=254)


class ReinitialisationEntree(BaseModel):
    jeton: str = Field(min_length=1, max_length=200)
    mot_de_passe: MotDePasse


class DesabonnementEntree(BaseModel):
    """Jeton du lien de désabonnement reçu par courriel (jamais dans une URL de l'API)."""
    jeton: str = Field(min_length=1, max_length=200)


class ProfilEntree(BaseModel):
    """Champs modifiables du profil ; les champs absents ou nuls restent inchangés."""

    nom: Texte200 | None = None
    organisation: Texte200 | None = None
    fonction: Texte200 | None = None
    theme: Literal["systeme", "clair", "sombre"] | None = None
    notifications_publication: bool | None = None


class ChangementMotDePasseEntree(BaseModel):
    actuel: str = Field(max_length=1024)
    nouveau: MotDePasse


# --- Réunions et prévisions affichées ---

MoisReunion = Annotated[str, StringConstraints(pattern=r"^\d{4}-(0[1-9]|1[0-2])$")]


class Qualite(BaseModel):
    figees_24m: int
    manquants_24m: int
    suspects_24m: int


class LignePrevision(BaseModel):
    market_id: int
    marche: str
    region: str
    cereale: str
    mois_origine: str
    mois_cible: str
    horizon: int
    dernier_prix: float | None
    prevision: float | None
    borne_basse: float | None
    borne_haute: float | None
    variation_pct: float | None
    alerte: bool
    reference: float | None
    libelle_reference: str
    motif_absence: str | None
    qualite: Qualite
    selectionnee: bool

    @computed_field
    @property
    def cereale_libelle(self) -> str:
        return libelles.libelle_cereale(self.cereale)

    @computed_field
    @property
    def region_libelle(self) -> str:
        return libelles.libelle_region(self.region)


class EtatSortie(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    etat: str
    grandeur: str
    message: str
    sous_surveillance: bool
    erreur_modele_3m: float | None
    erreur_reference_3m: float | None
    mois_de_suivi: int
    # Règle effective de la grandeur affichée : nulles quand aucune prévision n'est affichée.
    seuil_alerte_pct: float | None
    methode_intervalle: str | None


class VariationMoyenne(BaseModel):
    mil: float | None
    sorgho: float | None
    mais: float | None


class Chiffres(BaseModel):
    alertes: int
    marches_suivis: int
    variation_moyenne_pct: VariationMoyenne


class ReunionDisponible(BaseModel):
    mois_reunion: str
    mois_cible: str
    mois_origine: str
    horizon: int


class Reunion(BaseModel):
    mois_reunion: str
    mois_cible: str
    mois_origine: str | None
    dernier_mois_publie: str | None
    horizon: int
    etat: EtatSortie
    chiffres: Chiffres
    lignes: list[LignePrevision]


class SyntheseRegion(BaseModel):
    region: str
    cereale: str
    alertes: int
    variation_moyenne_pct: float | None
    marches_en_alerte: list[str]

    @computed_field
    @property
    def region_libelle(self) -> str:
        return libelles.libelle_region(self.region)


# --- Marchés, séries et fiche ---

Cereale = Literal["mil", "sorgho", "mais"]


class MarcheSortie(BaseModel):
    market_id: int
    nom: str
    region: str
    latitude: float
    longitude: float

    @computed_field
    @property
    def region_libelle(self) -> str:
        return libelles.libelle_region(self.region)


class Voisin(MarcheSortie):
    distance_km: float
    lignes: list[LignePrevision]


class FicheMarche(MarcheSortie):
    voisins: list[Voisin]
    lignes: list[LignePrevision]
    apercu_mois_suivant: list[LignePrevision]
    qualite: dict[str, Qualite]
    libelles_cereales: dict[str, str]


class PointSerie(BaseModel):
    mois: str
    prix: float | None
    fige: bool
    suspect: bool


class PrevisionPassee(BaseModel):
    mois_cible: str
    publiee_le: datetime
    prevision: float
    realise: float
    erreur: float


class ActionJournal(BaseModel):
    valeur: str
    libelle: str


class EntreeJournalSortie(BaseModel):
    id: int
    le: datetime
    acteur_id: int | None
    acteur_libelle: str
    action: str
    action_libelle: str
    cible: str | None
    details: dict
    ip: str | None


class PageJournal(BaseModel):
    elements: list[EntreeJournalSortie]
    total: int
    page: int
    par_page: int
    actions: list[ActionJournal]


LONGUEUR_MAX_MOTIF_REFUS = 500


def controler_motif_refus(motif: str) -> str:
    """Motif de refus débarrassé de ses espaces de bord, fins de ligne normalisées (``\\r\\n`` et
    ``\\r`` deviennent ``\\n``) avant stockage et envoi ; ``ValueError`` (message français) s'il est
    vide, trop long ou s'il contient un caractère de contrôle autre qu'un retour à la ligne :
    le motif est saisi dans une zone de texte et envoyé dans un courriel en texte brut."""
    motif = (motif or "").replace("\r\n", "\n").replace("\r", "\n").strip()
    if not motif:
        raise ValueError("Indiquez le motif du refus.")
    if len(motif) > LONGUEUR_MAX_MOTIF_REFUS:
        raise ValueError(f"Le motif ne doit pas dépasser {LONGUEUR_MAX_MOTIF_REFUS} caractères.")
    if any((ord(c) < 32 and c != "\n") or ord(c) == 127 for c in motif):
        raise ValueError("Le motif ne doit contenir aucun caractère de contrôle (hors retours à la ligne).")
    return motif


class RefusEntree(BaseModel):
    motif: str = Field(
        json_schema_extra={"minLength": 1, "maxLength": LONGUEUR_MAX_MOTIF_REFUS},
        description="Motif du refus, 500 caractères au plus, retours à la ligne permis.",
    )

    @field_validator("motif")
    @classmethod
    def _motif(cls, v: str) -> str:
        try:
            return controler_motif_refus(v)
        except ValueError as e:
            # Message français tel quel (sans le préfixe « Value error, » de Pydantic).
            raise PydanticCustomError("motif_invalide", str(e)) from None


class RoleEntree(BaseModel):
    role: Literal["utilisateur", "administrateur"]


class CompteAdmin(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    courriel: str
    nom: str
    organisation: str
    fonction: str
    motif: str
    role: str
    statut: str
    cree_le: datetime
    valide_le: datetime | None
    refuse_le: datetime | None
    motif_refus: str | None
    suppression_demandee_le: datetime | None

    @computed_field
    @property
    def role_libelle(self) -> str:
        return libelles.ROLES[self.role]

    @computed_field
    @property
    def statut_libelle(self) -> str:
        return libelles.STATUTS_COMPTE[self.statut]


LONGUEUR_MAX_CHAMP_COMPTE = 200
LONGUEUR_MAX_COURRIEL = 254
_CHAMPS_COMPTE = {"nom": "le nom", "organisation": "l'organisation", "fonction": "la fonction"}


class CreationCompteEntree(BaseModel):
    """Compte créé par un administrateur depuis l'interface (mêmes longueurs que la demande d'accès)."""

    courriel: str = Field(json_schema_extra={"minLength": 3, "maxLength": LONGUEUR_MAX_COURRIEL})
    nom: str = Field(json_schema_extra={"minLength": 1, "maxLength": LONGUEUR_MAX_CHAMP_COMPTE})
    organisation: str = Field(json_schema_extra={"minLength": 1, "maxLength": LONGUEUR_MAX_CHAMP_COMPTE})
    fonction: str = Field(json_schema_extra={"minLength": 1, "maxLength": LONGUEUR_MAX_CHAMP_COMPTE})
    role: Literal["utilisateur", "administrateur"]

    @field_validator("courriel")
    @classmethod
    def _courriel(cls, v: str) -> str:
        v = v.strip()
        if len(v) > LONGUEUR_MAX_COURRIEL:
            raise PydanticCustomError(
                "courriel_trop_long", f"Le courriel ne doit pas dépasser {LONGUEUR_MAX_COURRIEL} caractères."
            )
        try:
            return courriel_plausible(v)
        except ValueError:
            raise PydanticCustomError("courriel_invalide", "Courriel invalide.") from None

    @field_validator("nom", "organisation", "fonction")
    @classmethod
    def _texte(cls, v: str, info) -> str:
        v = v.strip()
        champ = _CHAMPS_COMPTE[info.field_name]
        if not v:
            raise PydanticCustomError("champ_vide", f"Renseignez {champ}.")
        if len(v) > LONGUEUR_MAX_CHAMP_COMPTE:
            raise PydanticCustomError(
                "champ_trop_long",
                f"{champ[0].upper()}{champ[1:]} ne doit pas dépasser {LONGUEUR_MAX_CHAMP_COMPTE} caractères.",
            )
        return v


class LienAccesSortie(BaseModel):
    """Lien d'accès (usage unique, 72 h) remis une seule fois à l'administrateur, avec le compte concerné.

    ``courriel_envoye`` est vrai si le même lien est aussi parti par courriel (courriels actifs et envoi réussi).
    """

    compte: CompteAdmin
    lien: str
    lien_expire_le: datetime
    courriel_envoye: bool


class CompteursComptes(BaseModel):
    en_attente: int
    actif: int
    desactive: int
    refuse: int
    suppression_demandee: int


class PageComptes(BaseModel):
    elements: list[CompteAdmin]
    total: int
    page: int
    par_page: int
    compteurs: CompteursComptes


# --- Publications et travaux (administration) ---

class EtapeSortie(BaseModel):
    code: str
    statut: str
    message: str | None
    debut: datetime | None
    fin: datetime | None

    @computed_field
    @property
    def libelle(self) -> str:
        return libelles.ETAPES.get(self.code, self.code)

    @computed_field
    @property
    def statut_libelle(self) -> str:
        return libelles.STATUTS_ETAPE.get(self.statut, self.statut)


class TravailSortie(BaseModel):
    id: int
    # Un travail interrompu (processus arrêté) est montré en échec sans être modifié : ``interrompu`` vrai.
    statut: str
    interrompu: bool
    source: str
    debut: datetime
    fin: datetime | None
    cree_par_libelle: str
    publication_id: int | None
    etapes: list[EtapeSortie]

    @computed_field
    @property
    def statut_libelle(self) -> str:
        return libelles.STATUTS_TRAVAIL[self.statut]

    @computed_field
    @property
    def source_libelle(self) -> str:
        return libelles.SOURCES_TRAVAIL[self.source]


class ControleSortie(BaseModel):
    code: str
    libelle: str
    niveau: str
    message: str
    details: list[dict]
    valeur: float | None = None  # mesure chiffrée du contrôle (dérive : % de lignes hors intervalle)

    @computed_field
    @property
    def niveau_libelle(self) -> str:
        return libelles.NIVEAUX_CONTROLE[self.niveau]


class RapportQualite(BaseModel):
    niveau: str
    controles: list[ControleSortie]

    @computed_field
    @property
    def niveau_libelle(self) -> str:
        return libelles.NIVEAUX_CONTROLE[self.niveau]


class PublicationAdmin(BaseModel):
    id: int
    statut: str
    source: str
    methode: str
    mois_origine: str
    cree_le: datetime
    publiee_le: datetime | None
    abandonnee_le: datetime | None
    auteur_libelle: str
    publiee_par_libelle: str | None
    version_modele: str | None
    commit: str | None
    empreinte_modele: str | None
    empreinte_donnees: str | None
    travail_id: int | None

    @computed_field
    @property
    def statut_libelle(self) -> str:
        return libelles.STATUTS_PUBLICATION[self.statut]

    @computed_field
    @property
    def source_libelle(self) -> str:
        return libelles.SOURCES_PUBLICATION[self.source]

    @computed_field
    @property
    def methode_libelle(self) -> str:
        return libelles.METHODES_PUBLICATION[self.methode]


class PublicationDetail(BaseModel):
    publication: PublicationAdmin
    travail: TravailSortie | None
    rapport: RapportQualite | None
    apercu_h3: list[LignePrevision]
    apercu_h4: list[LignePrevision]
    publiable: bool
    motif_non_publiable: str | None
    acquittement_requis: bool


class PublierEntree(BaseModel):
    acquittement: bool = False


class AlertesSuivi(BaseModel):
    justes: int
    manquees: int
    fausses: int


class MesuresSuivi(BaseModel):
    """Mesures d'un ensemble de prévisions suivies (erreurs en FCFA/kg ; avantage < 0 : le modèle fait mieux)."""
    cas: int
    mae_modele: float | None
    mae_reference: float | None
    avantage: float | None
    couverture_pct: float | None
    cas_bornes: int  # lignes ayant les deux bornes de l'intervalle (base de la couverture)
    alertes: AlertesSuivi


class MoisSuiviSortie(MesuresSuivi):
    mois_cible: str
    publication_id: int
    mois_origine: str
    publiee_le: datetime
    prix_revises: int


class RegionSuivie(MesuresSuivi):
    region: str
    region_libelle: str


class CerealeSuivie(MesuresSuivi):
    cereale: str
    cereale_libelle: str


class SuiviSortie(BaseModel):
    horizon: int
    debut_suivi: str
    mois: list[MoisSuiviSortie]
    par_region: list[RegionSuivie]
    par_cereale: list[CerealeSuivie]
    cumul: MesuresSuivi | None
    message_vide: str | None
    message_lot_final: str
    lien_lot_final: str
    seuil_evenement_pct: int  # hausse réelle « de plus de N % » par rapport au dernier prix de l'origine


# --- Surveillance et vue d'ensemble de l'administration ---

class IndicateurSortie(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    code: str
    nom: str
    calcul: str
    seuil: str
    valeur: float | None
    valeur_texte: str
    statut: Literal["ok", "alerte", "indisponible"]
    statut_libelle: str
    action: str


class SurveillanceSortie(BaseModel):
    indicateurs: list[IndicateurSortie]
    bandeau: EtatSortie | None
    mois_reunion: str
    rapport: RapportQualite | None
    rapport_publication_id: int | None
    cereales: dict[str, str]  # libellés des céréales (code → libellé) pour les détails du rapport


class DecompteNotifications(BaseModel):
    """Courriels de la dernière publication, par statut d'envoi."""
    envoyees: int
    en_attente: int
    echec: int
    ignorees: int
    # Lignes que « python -m taches.envoyer_notifications » traiterait : en attente, ou en échec à moins de
    # 3 tentatives (au-delà, l'échec est définitif).
    relancables: int
    # Libellés des quatre décomptes (clé : envoyees, en_attente, echec, ignorees), dans l'ordre d'affichage.
    libelles: dict[str, str]


class ApercuSortie(BaseModel):
    demandes_en_attente: int
    suppressions_demandees: int
    derniere_publication: PublicationAdmin | None
    brouillon: PublicationAdmin | None
    travail_en_cours: TravailSortie | None
    bandeau: EtatSortie | None
    mois_reunion: str
    # Nul sans publication publiée.
    notifications_derniere_publication: DecompteNotifications | None
    # Faux tant qu'aucun serveur SMTP n'est configuré ; le message (nul sinon) donne la commande des liens.
    courriels_actifs: bool
    message_courriels: str | None
