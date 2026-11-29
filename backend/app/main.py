"""Punto de entrada de la API.

Arrancar en desarrollo (desde la carpeta backend/):
    uv run alembic upgrade head
    uv run uvicorn app.main:app --reload --reload-dir app
"""
import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app import __version__
from app.api.routes import api_router
from app.core.config import Settings, get_settings
from app.core.logging import configurar_logging
from app.db.session import crear_engine, crear_session_factory

logger = logging.getLogger(__name__)


def create_app(settings: Settings | None = None) -> FastAPI:
    """Crea la aplicación. Recibir `settings` permite usar otra configuración en los tests."""
    settings = settings or get_settings()
    configurar_logging(settings.log_level)
    engine = crear_engine(settings.database_url)

    @asynccontextmanager
    async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
        logger.info("API iniciada (entorno: %s)", settings.environment)
        yield
        engine.dispose()  # cierra las conexiones al apagar

    app = FastAPI(title=settings.app_name, version=__version__, lifespan=lifespan)
    # Los endpoints leen estos objetos de aquí (ver app/api/deps.py), no de variables
    # globales, para que cada instancia de la app use los suyos (útil en los tests).
    app.state.settings = settings
    app.state.engine = engine
    app.state.session_factory = crear_session_factory(engine)

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    app.include_router(api_router)
    return app


app = create_app()
