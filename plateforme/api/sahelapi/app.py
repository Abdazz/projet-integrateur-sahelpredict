"""Fabrique de l'application FastAPI."""
from fastapi import FastAPI

from .routes import meta

PREFIXE = "/api/v1"


def creer_app() -> FastAPI:
    app = FastAPI(title="SahelPredict", version="1.0")
    app.include_router(meta.routeur, prefix=PREFIXE)
    return app
