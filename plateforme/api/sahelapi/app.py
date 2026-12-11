"""Fabrique de l'application FastAPI."""
from fastapi import Depends, FastAPI

from .routes import (
    admin_comptes, admin_journal, admin_publications, admin_surveillance, auth, compte, exports, favoris, marches,
    meta, notifications, reunions, selections, suivi,
)
from .securite import origine_controlee

PREFIXE = "/api/v1"


def creer_app() -> FastAPI:
    # Le contrôle d'origine s'applique à toutes les routes (il ne concerne que POST, PUT, PATCH, DELETE).
    app = FastAPI(title="SahelPredict", version="1.0", dependencies=[Depends(origine_controlee)])
    app.include_router(meta.routeur, prefix=PREFIXE)
    app.include_router(auth.routeur, prefix=PREFIXE)
    app.include_router(compte.routeur, prefix=PREFIXE)
    app.include_router(reunions.routeur, prefix=PREFIXE)
    app.include_router(marches.routeur, prefix=PREFIXE)
    app.include_router(selections.routeur, prefix=PREFIXE)
    app.include_router(favoris.routeur, prefix=PREFIXE)
    app.include_router(notifications.routeur, prefix=PREFIXE)
    app.include_router(exports.routeur, prefix=PREFIXE)
    app.include_router(suivi.routeur, prefix=PREFIXE)
    app.include_router(admin_journal.routeur, prefix=PREFIXE)
    app.include_router(admin_comptes.routeur, prefix=PREFIXE)
    app.include_router(admin_publications.routeur, prefix=PREFIXE)
    app.include_router(admin_surveillance.routeur, prefix=PREFIXE)
    return app


# Instance servie par uvicorn : uvicorn sahelapi.app:app
app = creer_app()
