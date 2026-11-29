"""Ofertas recopiladas, su relación con el usuario y el registro de búsquedas."""
from __future__ import annotations

from datetime import date, datetime
from typing import TYPE_CHECKING

from sqlalchemy import (
    JSON,
    Boolean,
    CheckConstraint,
    Date,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, TimestampMixin, ahora_utc
from app.models.enums import (
    EstadoEjecucion,
    EstadoOferta,
    EstadoUsuarioOferta,
    Modalidad,
    enum_columna,
)

if TYPE_CHECKING:
    from app.models.usuario import Usuario


class Oferta(TimestampMixin, Base):
    """Una oferta de prácticas, sea de la fuente que sea (Workday, Adzuna…)."""

    __tablename__ = "ofertas"
    # Una oferta se identifica por su fuente y el id que le da esa fuente.
    __table_args__ = (UniqueConstraint("fuente", "id_externo"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    fuente: Mapped[str] = mapped_column(String(50))  # "workday", "adzuna"…
    id_externo: Mapped[str] = mapped_column(String(255))
    # Huella empresa+título+ciudad normalizados: detecta la misma oferta en varias fuentes
    huella: Mapped[str] = mapped_column(String(64), index=True)

    empresa: Mapped[str] = mapped_column(String(200), index=True)
    titulo: Mapped[str] = mapped_column(String(300))
    descripcion: Mapped[str | None] = mapped_column(Text)
    requisitos: Mapped[str | None] = mapped_column(Text)
    ubicacion: Mapped[str | None] = mapped_column(String(300))
    pais: Mapped[str | None] = mapped_column(String(100), index=True)
    modalidad: Mapped[Modalidad] = mapped_column(
        enum_columna(Modalidad), default=Modalidad.DESCONOCIDA
    )
    duracion_meses: Mapped[int | None] = mapped_column(Integer)

    url: Mapped[str] = mapped_column(String(1000))
    url_inscripcion: Mapped[str | None] = mapped_column(String(1000))

    fecha_publicacion: Mapped[date | None] = mapped_column(Date)
    fecha_exacta: Mapped[bool] = mapped_column(Boolean, default=False)
    primera_vez: Mapped[datetime] = mapped_column(default=ahora_utc)
    ultima_vez: Mapped[datetime] = mapped_column(default=ahora_utc)
    estado: Mapped[EstadoOferta] = mapped_column(
        enum_columna(EstadoOferta), default=EstadoOferta.ACTIVA, index=True
    )

    usuarios: Mapped[list[UsuarioOferta]] = relationship(
        back_populates="oferta", cascade="all, delete-orphan"
    )


class UsuarioOferta(TimestampMixin, Base):
    """Estado y compatibilidad de una oferta para un usuario concreto."""

    __tablename__ = "usuario_ofertas"
    __table_args__ = (
        UniqueConstraint("usuario_id", "oferta_id"),
        CheckConstraint(
            "puntuacion IS NULL OR (puntuacion >= 0 AND puntuacion <= 100)",
            name="puntuacion_0_100",
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    usuario_id: Mapped[int] = mapped_column(
        ForeignKey("usuarios.id", ondelete="CASCADE"), index=True
    )
    oferta_id: Mapped[int] = mapped_column(ForeignKey("ofertas.id", ondelete="CASCADE"))
    estado: Mapped[EstadoUsuarioOferta] = mapped_column(
        enum_columna(EstadoUsuarioOferta), default=EstadoUsuarioOferta.NUEVA, index=True
    )
    puntuacion: Mapped[float | None] = mapped_column(Float)  # 0-100 (fase 4)
    desglose_puntuacion: Mapped[dict] = mapped_column(JSON, default=dict)
    notas: Mapped[str | None] = mapped_column(Text)
    notificada_el: Mapped[datetime | None] = mapped_column()

    usuario: Mapped[Usuario] = relationship(back_populates="ofertas")
    oferta: Mapped[Oferta] = relationship(back_populates="usuarios")


class EjecucionBusqueda(Base):
    """Una pasada del buscador por una fuente: cuándo, cómo acabó y qué encontró."""

    __tablename__ = "ejecuciones_busqueda"

    id: Mapped[int] = mapped_column(primary_key=True)
    fuente: Mapped[str] = mapped_column(String(50), index=True)
    inicio: Mapped[datetime] = mapped_column(default=ahora_utc)
    fin: Mapped[datetime | None] = mapped_column()
    estado: Mapped[EstadoEjecucion] = mapped_column(
        enum_columna(EstadoEjecucion), default=EstadoEjecucion.EN_CURSO
    )
    ofertas_encontradas: Mapped[int] = mapped_column(Integer, default=0)
    ofertas_nuevas: Mapped[int] = mapped_column(Integer, default=0)
    ofertas_expiradas: Mapped[int] = mapped_column(Integer, default=0)
    error: Mapped[str | None] = mapped_column(Text)
