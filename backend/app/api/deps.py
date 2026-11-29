"""Dependencias compartidas por los endpoints (se inyectan con `Depends`)."""
from typing import Annotated

from fastapi import Depends, Request

from app.core.config import Settings


def get_app_settings(request: Request) -> Settings:
    """Configuración con la que se creó la aplicación que atiende la petición."""
    return request.app.state.settings


SettingsDep = Annotated[Settings, Depends(get_app_settings)]
