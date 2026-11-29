"""Dependencias compartidas por los endpoints (se inyectan con `Depends`)."""
from collections.abc import Iterator
from typing import Annotated

from fastapi import Depends, HTTPException, Request, status
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.models import Usuario
from app.services import perfil_service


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


def get_usuario(db: DbDep) -> Usuario:
    """El usuario de la app (MVP de un solo usuario). 404 si aún no ha creado su perfil."""
    usuario = perfil_service.obtener_usuario(db)
    if usuario is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Todavía no has creado tu perfil. Créalo con PUT /api/perfil.",
        )
    return usuario


UsuarioDep = Annotated[Usuario, Depends(get_usuario)]
