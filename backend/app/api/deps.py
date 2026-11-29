"""Dependencias compartidas por los endpoints (se inyectan con `Depends`)."""
from collections.abc import Iterator
from typing import Annotated

from fastapi import Depends, Request
from sqlalchemy.orm import Session

from app.core.config import Settings


def get_app_settings(request: Request) -> Settings:
    """Configuración con la que se creó la aplicación que atiende la petición."""
    return request.app.state.settings


def get_db(request: Request) -> Iterator[Session]:
    """Abre una sesión de base de datos por petición y la cierra al terminar.

    Si el endpoint lanza una excepción, los cambios sin confirmar se descartan.
    """
    with request.app.state.session_factory() as session:
        yield session


SettingsDep = Annotated[Settings, Depends(get_app_settings)]
DbDep = Annotated[Session, Depends(get_db)]
