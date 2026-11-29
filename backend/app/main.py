"""Punto de entrada de la API.

Arrancar en desarrollo (desde la carpeta backend/):
    uv run uvicorn app.main:app --reload
"""
import logging

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app import __version__
from app.api.routes import api_router
from app.core.config import Settings, get_settings
from app.core.logging import configurar_logging

logger = logging.getLogger(__name__)


def create_app(settings: Settings | None = None) -> FastAPI:
    """Crea la aplicación. Recibir `settings` permite usar otra configuración en los tests."""
    settings = settings or get_settings()
    configurar_logging(settings.log_level)

    app = FastAPI(title=settings.app_name, version=__version__)
    # Los endpoints leen la configuración de aquí (ver app/api/deps.py), no de la global,
    # para que cada instancia de la app use la suya.
    app.state.settings = settings
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    app.include_router(api_router)

    logger.info("API iniciada (entorno: %s)", settings.environment)
    return app


app = create_app()
