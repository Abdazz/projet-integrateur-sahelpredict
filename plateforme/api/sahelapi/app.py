"""Fabrique de l'application FastAPI."""
from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI

from .config import reglages
from .routes import (
    admin_comptes, admin_journal, admin_publications, admin_surveillance, auth, compte, exports, favoris, marches,
    meta, notifications, reunions, selections, suivi,
)
from .securite import origine_controlee

PREFIXE = "/api/v1"


@asynccontextmanager
async def _demarrage(app: FastAPI):
    """Lit les réglages au démarrage : en production, des réglages incomplets ou dangereux arrêtent le
    serveur (« Application startup failed ») avec un message qui nomme la variable fautive, au lieu de
    répondre 500 à chaque requête. La génération du contrat OpenAPI ne démarre pas l'application."""
    reglages()
    yield


def creer_app() -> FastAPI:
    # Le contrôle d'origine s'applique à toutes les routes (il ne concerne que POST, PUT, PATCH, DELETE).
    app = FastAPI(title="SahelPredict", version="1.0", dependencies=[Depends(origine_controlee)],
                  lifespan=_demarrage)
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
