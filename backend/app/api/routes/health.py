"""Endpoint de estado: permite comprobar que la API y la base de datos responden."""
import logging
from typing import Literal

from fastapi import APIRouter, Response, status
from pydantic import BaseModel
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from app import __version__
from app.api.deps import DbDep, SettingsDep

logger = logging.getLogger(__name__)
router = APIRouter(tags=["estado"])


class HealthResponse(BaseModel):
    status: Literal["ok", "error"]
    version: str
    environment: str
    database: Literal["ok", "error"]


@router.get("/health", response_model=HealthResponse, summary="Estado de la API")
def health(settings: SettingsDep, db: DbDep, response: Response) -> HealthResponse:
    try:
        db.execute(text("SELECT 1"))
        database = "ok"
    except SQLAlchemyError:
        logger.exception("La base de datos no responde")
        database = "error"
        response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE

    return HealthResponse(
        status="ok" if database == "ok" else "error",
        version=__version__,
        environment=settings.environment,
        database=database,
    )
