"""Consultation du journal d'audit (administrateurs)."""
from datetime import date, datetime, time, timedelta, timezone
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Query
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from .. import libelles
from ..audit import ACTIONS
from ..db import session
from ..modeles import Compte, EntreeJournal
from ..schemas import ActionJournal, EntreeJournalSortie, PageJournal
from ..securite import administrateur

PAR_PAGE = 50

routeur = APIRouter(prefix="/admin", dependencies=[Depends(administrateur)])

ActionFiltre = Literal[*ACTIONS]


def _libelle_acteur(acteur_id: int | None, comptes: dict[int, Compte]) -> str:
    if acteur_id is None:
        return "système"
    compte = comptes.get(acteur_id)
    if compte is None:
        return f"compte supprimé n° {acteur_id}"
    return f"{compte.nom} ({compte.courriel})"


@routeur.get("/journal", response_model=PageJournal)
def journal(
    action: Annotated[ActionFiltre | None, Query()] = None,
    du: Annotated[date | None, Query()] = None,
    au: Annotated[date | None, Query()] = None,
    acteur: Annotated[str | None, Query(max_length=200)] = None,
    page: Annotated[int, Query(ge=1)] = 1,
    bd: Session = Depends(session),
) -> PageJournal:
    """Entrées du journal, les plus récentes d'abord ; ``du`` et ``au`` inclus (jours entiers en UTC).

    ``acteur`` cherche (sans casse) dans le nom ou le courriel des comptes existants : les entrées
    d'un compte supprimé et les entrées système (acteur nul) ne peuvent pas y correspondre.
    """
    requete = select(EntreeJournal)
    if action:
        requete = requete.where(EntreeJournal.action == action)
    if du:
        requete = requete.where(EntreeJournal.le >= datetime.combine(du, time.min, timezone.utc))
    if au:
        requete = requete.where(
            EntreeJournal.le < datetime.combine(au + timedelta(days=1), time.min, timezone.utc)
        )
    recherche = (acteur or "").strip()
    if recherche:
        motif = "%" + recherche.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_") + "%"
        requete = requete.where(EntreeJournal.acteur_id.in_(
            select(Compte.id).where(or_(
                Compte.nom.ilike(motif, escape="\\"), Compte.courriel.ilike(motif, escape="\\"),
            ))
        ))
    total = bd.execute(select(func.count()).select_from(requete.subquery())).scalar_one()
    entrees = bd.execute(
        requete.order_by(EntreeJournal.le.desc(), EntreeJournal.id.desc())
        .limit(PAR_PAGE).offset((page - 1) * PAR_PAGE)
    ).scalars().all()
    ids = {e.acteur_id for e in entrees if e.acteur_id is not None}
    comptes = (
        {c.id: c for c in bd.execute(select(Compte).where(Compte.id.in_(ids))).scalars()} if ids else {}
    )
    return PageJournal(
        elements=[
            EntreeJournalSortie(
                id=e.id, le=e.le, acteur_id=e.acteur_id,
                acteur_libelle=_libelle_acteur(e.acteur_id, comptes), action=e.action,
                action_libelle=libelles.ACTIONS_AUDIT[e.action], cible=e.cible,
                details=e.details, ip=e.ip,
            )
            for e in entrees
        ],
        total=total, page=page, par_page=PAR_PAGE,
        actions=[ActionJournal(valeur=a, libelle=libelles.ACTIONS_AUDIT[a]) for a in ACTIONS],
    )
