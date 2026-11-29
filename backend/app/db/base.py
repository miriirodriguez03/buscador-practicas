"""Clase base de los modelos SQLAlchemy y piezas comunes."""
from datetime import UTC, datetime

from sqlalchemy import DateTime, MetaData
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column
from sqlalchemy.types import TypeDecorator

# Nombres fijos para índices y restricciones. Alembic los necesita para poder
# modificarlas o borrarlas en migraciones futuras (sobre todo en SQLite).
NAMING_CONVENTION = {
    "ix": "ix_%(column_0_label)s",
    "uq": "uq_%(table_name)s_%(column_0_N_name)s",
    "ck": "ck_%(table_name)s_%(constraint_name)s",
    "fk": "fk_%(table_name)s_%(column_0_name)s_%(referred_table_name)s",
    "pk": "pk_%(table_name)s",
}


def ahora_utc() -> datetime:
    return datetime.now(UTC)


class FechaHoraUTC(TypeDecorator):
    """Fecha y hora que siempre se guarda en UTC y se devuelve con zona horaria.

    SQLite no guarda la zona horaria: sin esto, las fechas leídas de la base de datos
    no se podrían comparar con `ahora_utc()` (Python da TypeError). En PostgreSQL se
    usa su tipo nativo TIMESTAMP WITH TIME ZONE.
    """

    impl = DateTime(timezone=True)
    cache_ok = True

    def process_bind_param(self, value, dialect):
        if value is None:
            return None
        if value.tzinfo is None:
            raise ValueError(f"Fecha sin zona horaria: {value!r}. Usa ahora_utc().")
        return value.astimezone(UTC)

    def process_result_value(self, value, dialect):
        if value is None:
            return None
        return value.replace(tzinfo=UTC) if value.tzinfo is None else value.astimezone(UTC)


class Base(DeclarativeBase):
    metadata = MetaData(naming_convention=NAMING_CONVENTION)
    # Toda columna anotada como datetime usa FechaHoraUTC.
    type_annotation_map = {datetime: FechaHoraUTC}


class TimestampMixin:
    """Añade las columnas created_at y updated_at, en UTC."""

    created_at: Mapped[datetime] = mapped_column(default=ahora_utc)
    updated_at: Mapped[datetime] = mapped_column(default=ahora_utc, onupdate=ahora_utc)
