"""Modelos de la base de datos.

Importarlos todos aquí hace que se registren en `Base.metadata`, que es lo que usa
Alembic para generar las migraciones.
"""
from app.db.base import Base
from app.models.enums import (
    EstadoEjecucion,
    EstadoOferta,
    EstadoUsuarioOferta,
    Modalidad,
    NivelHabilidad,
)
from app.models.oferta import EjecucionBusqueda, Oferta, UsuarioOferta
from app.models.usuario import (
    Habilidad,
    Perfil,
    PerfilHabilidad,
    PreferenciasBusqueda,
    Usuario,
)

__all__ = [
    "Base",
    "EjecucionBusqueda",
    "EstadoEjecucion",
    "EstadoOferta",
    "EstadoUsuarioOferta",
    "Habilidad",
    "Modalidad",
    "NivelHabilidad",
    "Oferta",
    "Perfil",
    "PerfilHabilidad",
    "PreferenciasBusqueda",
    "Usuario",
    "UsuarioOferta",
]
