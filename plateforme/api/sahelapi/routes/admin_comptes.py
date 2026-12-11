"""Administration des comptes (administrateurs) : liste, création, liens d'accès, décisions, rôles, suppression."""
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, Response
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from .. import gestion_comptes
from ..db import session
from ..gestion_comptes import AccesRefuse, ActionInterdite, CompteInconnu, ErreurCompte, LienAcces
from ..modeles import Compte
from ..schemas import (
    CompteAdmin, CompteursComptes, CreationCompteEntree, LienAccesSortie, PageComptes, RefusEntree, RoleEntree,
)
from ..securite import adresse_ip, administrateur

PAR_PAGE = 25

routeur = APIRouter(prefix="/admin", dependencies=[Depends(administrateur)])

StatutFiltre = Annotated[
    str | None, Query(pattern="^(en_attente|actif|desactive|refuse)$")
]


def _compte(bd: Session, id_: int) -> Compte:
    compte = bd.get(Compte, id_)
    if compte is None:
        raise HTTPException(404, "Compte inconnu")
    return compte


def _executer(fonction, *args, **kwargs):
    """Appelle le service et traduit ses erreurs en réponses HTTP."""
    try:
        return fonction(*args, **kwargs)
    except AccesRefuse as e:
        raise HTTPException(403, str(e)) from None
    except ActionInterdite as e:
        raise HTTPException(409, str(e)) from None
    except CompteInconnu:
        raise HTTPException(404, "Compte inconnu") from None
    except ErreurCompte as e:
        raise HTTPException(422, str(e)) from None


def _compteurs(bd: Session) -> CompteursComptes:
    par_statut = dict(bd.execute(select(Compte.statut, func.count()).group_by(Compte.statut)).all())
    demandes = bd.execute(
        select(func.count()).select_from(Compte).where(Compte.suppression_demandee_le.is_not(None))
    ).scalar_one()
    return CompteursComptes(
        en_attente=par_statut.get("en_attente", 0), actif=par_statut.get("actif", 0),
        desactive=par_statut.get("desactive", 0), refuse=par_statut.get("refuse", 0),
        suppression_demandee=demandes,
    )


@routeur.get("/comptes", response_model=PageComptes)
def lister_comptes(
    statut: StatutFiltre = None,
    recherche: Annotated[str | None, Query(max_length=200)] = None,
    suppression_demandee: bool | None = None,
    page: Annotated[int, Query(ge=1)] = 1,
    bd: Session = Depends(session),
) -> PageComptes:
    requete = gestion_comptes.requete_comptes(statut, recherche, suppression_demandee)
    total = bd.execute(select(func.count()).select_from(requete.order_by(None).subquery())).scalar_one()
    comptes = bd.execute(requete.limit(PAR_PAGE).offset((page - 1) * PAR_PAGE)).scalars().all()
    return PageComptes(
        elements=[CompteAdmin.model_validate(c) for c in comptes], total=total, page=page,
        par_page=PAR_PAGE, compteurs=_compteurs(bd),
    )


def _lien_sortie(reponse: Response, compte: Compte, lien: LienAcces) -> LienAccesSortie:
    """Réponse qui porte un lien d'accès : jamais mise en cache (le lien n'est remis qu'une fois)."""
    reponse.headers["Cache-Control"] = "no-store"
    return LienAccesSortie(
        compte=CompteAdmin.model_validate(compte), lien=lien.adresse, lien_expire_le=lien.expire_le,
        courriel_envoye=lien.courriel_envoye,
    )


@routeur.post("/comptes", response_model=LienAccesSortie, status_code=201)
def creer_compte(
    corps: CreationCompteEntree, reponse: Response, acteur: Compte = Depends(administrateur),
    ip: str = Depends(adresse_ip), bd: Session = Depends(session),
) -> LienAccesSortie:
    """Crée un compte actif sur invitation et renvoie, une seule fois, son lien d'accès (usage unique, 72 h).

    Si les courriels sont actifs, le même lien part aussi par courriel (``courriel_envoye``). 409 si un compte
    existe déjà pour ce courriel (sans tenir compte de la casse)."""
    compte, lien = _executer(
        gestion_comptes.inviter_compte, bd, corps.courriel, corps.nom, corps.organisation, corps.fonction,
        admin=corps.role == "administrateur", acteur_id=acteur.id, ip=ip,
    )
    return _lien_sortie(reponse, compte, lien)


@routeur.post("/comptes/{compte_id}/lien", response_model=LienAccesSortie)
def creer_lien(
    compte_id: int, reponse: Response, acteur: Compte = Depends(administrateur),
    ip: str = Depends(adresse_ip), bd: Session = Depends(session),
) -> LienAccesSortie:
    """Nouveau lien d'accès (usage unique, 72 h) pour un compte actif ; les liens précédents deviennent
    invalides. Rien n'est envoyé par courriel : l'administrateur transmet le lien par ses propres moyens."""
    compte = _compte(bd, compte_id)
    lien = _executer(gestion_comptes.nouveau_lien, bd, compte, acteur.id, ip)
    return _lien_sortie(reponse, compte, lien)


@routeur.post("/comptes/{compte_id}/valider", response_model=CompteAdmin)
def valider(
    compte_id: int, acteur: Compte = Depends(administrateur), ip: str = Depends(adresse_ip),
    bd: Session = Depends(session),
) -> Compte:
    return _executer(gestion_comptes.valider, bd, _compte(bd, compte_id), acteur.id, ip)


@routeur.post("/comptes/{compte_id}/refuser", response_model=CompteAdmin)
def refuser(
    compte_id: int, corps: RefusEntree, acteur: Compte = Depends(administrateur),
    ip: str = Depends(adresse_ip), bd: Session = Depends(session),
) -> Compte:
    return _executer(gestion_comptes.refuser, bd, _compte(bd, compte_id), corps.motif, acteur.id, ip)


@routeur.post("/comptes/{compte_id}/desactiver", response_model=CompteAdmin)
def desactiver(
    compte_id: int, acteur: Compte = Depends(administrateur), ip: str = Depends(adresse_ip),
    bd: Session = Depends(session),
) -> Compte:
    return _executer(gestion_comptes.desactiver, bd, _compte(bd, compte_id), acteur.id, ip)


@routeur.post("/comptes/{compte_id}/reactiver", response_model=CompteAdmin)
def reactiver(
    compte_id: int, acteur: Compte = Depends(administrateur), ip: str = Depends(adresse_ip),
    bd: Session = Depends(session),
) -> Compte:
    return _executer(gestion_comptes.reactiver, bd, _compte(bd, compte_id), acteur.id, ip)


@routeur.patch("/comptes/{compte_id}/role", response_model=CompteAdmin)
def changer_role(
    compte_id: int, corps: RoleEntree, acteur: Compte = Depends(administrateur),
    ip: str = Depends(adresse_ip), bd: Session = Depends(session),
) -> Compte:
    return _executer(gestion_comptes.changer_role, bd, _compte(bd, compte_id), corps.role, acteur.id, ip)


@routeur.delete("/comptes/{compte_id}", status_code=204)
def supprimer(
    compte_id: int, acteur: Compte = Depends(administrateur), ip: str = Depends(adresse_ip),
    bd: Session = Depends(session),
) -> Response:
    _executer(gestion_comptes.supprimer, bd, _compte(bd, compte_id), acteur.id, ip)
    return Response(status_code=204)
