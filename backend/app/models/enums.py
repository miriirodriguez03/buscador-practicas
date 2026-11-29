"""Valores permitidos en las columnas de tipo «lista cerrada»."""
from enum import StrEnum

from sqlalchemy import Enum as SAEnum


class Modalidad(StrEnum):
    PRESENCIAL = "presencial"
    HIBRIDA = "hibrida"
    REMOTA = "remota"
    DESCONOCIDA = "desconocida"


class EstadoOferta(StrEnum):
    """Si la oferta sigue publicada en su portal."""

    ACTIVA = "activa"
    EXPIRADA = "expirada"


class EstadoUsuarioOferta(StrEnum):
    """Lo que el usuario ha decidido hacer con una oferta (columnas del panel)."""

    NUEVA = "nueva"
    GUARDADA = "guardada"
    PENDIENTE = "pendiente"
    APLICADA = "aplicada"
    DESCARTADA = "descartada"


class NivelHabilidad(StrEnum):
    BASICO = "basico"
    INTERMEDIO = "intermedio"
    AVANZADO = "avanzado"


class EstadoEjecucion(StrEnum):
    EN_CURSO = "en_curso"
    COMPLETADA = "completada"
    FALLIDA = "fallida"


def enum_columna(enum_cls: type[StrEnum]) -> SAEnum:
    """Guarda el valor del enum como texto ("hibrida"), con una restricción CHECK.

    Se usa texto y no un tipo ENUM nativo para que funcione igual en SQLite y PostgreSQL.
    """
    return SAEnum(
        enum_cls,
        name=enum_cls.__name__.lower(),
        native_enum=False,
        create_constraint=True,
        validate_strings=True,
        length=20,
        values_callable=lambda e: [m.value for m in e],
    )
