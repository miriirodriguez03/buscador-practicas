"""Usuario, perfil académico/profesional, habilidades y preferencias de búsqueda."""
from __future__ import annotations

from typing import TYPE_CHECKING

from sqlalchemy import JSON, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, TimestampMixin
from app.models.enums import NivelHabilidad, enum_columna

if TYPE_CHECKING:
    from app.models.oferta import UsuarioOferta


class Usuario(TimestampMixin, Base):
    """De momento hay un único usuario (MVP local), pero todo cuelga de su id."""

    __tablename__ = "usuarios"

    id: Mapped[int] = mapped_column(primary_key=True)
    nombre: Mapped[str] = mapped_column(String(120))
    email: Mapped[str | None] = mapped_column(String(254), unique=True)

    perfil: Mapped[Perfil | None] = relationship(
        back_populates="usuario", cascade="all, delete-orphan", uselist=False
    )
    preferencias: Mapped[PreferenciasBusqueda | None] = relationship(
        back_populates="usuario", cascade="all, delete-orphan", uselist=False
    )
    ofertas: Mapped[list[UsuarioOferta]] = relationship(
        back_populates="usuario", cascade="all, delete-orphan"
    )


class Perfil(TimestampMixin, Base):
    __tablename__ = "perfiles"

    id: Mapped[int] = mapped_column(primary_key=True)
    usuario_id: Mapped[int] = mapped_column(
        ForeignKey("usuarios.id", ondelete="CASCADE"), unique=True
    )
    titulacion: Mapped[str | None] = mapped_column(String(200))
    universidad: Mapped[str | None] = mapped_column(String(200))
    anio_fin_estudios: Mapped[int | None] = mapped_column(Integer)
    experiencia: Mapped[str | None] = mapped_column(Text)
    # Lista de {"idioma": "Inglés", "nivel": "C1"}
    idiomas: Mapped[list[dict]] = mapped_column(JSON, default=list)
    # Texto del CV, para el cálculo de compatibilidad (fase 4). Nunca sale del equipo sin permiso.
    cv_texto: Mapped[str | None] = mapped_column(Text)

    usuario: Mapped[Usuario] = relationship(back_populates="perfil")
    habilidades: Mapped[list[PerfilHabilidad]] = relationship(
        back_populates="perfil", cascade="all, delete-orphan"
    )


class Habilidad(Base):
    """Catálogo de habilidades (Python, SolidWorks, ISO 13485…) de perfiles y ofertas."""

    __tablename__ = "habilidades"

    id: Mapped[int] = mapped_column(primary_key=True)
    # Como se escribió la primera vez ("SolidWorks"); es lo que se muestra
    nombre: Mapped[str] = mapped_column(String(100))
    # Normalizado ("solidworks", ver utils.texto.normalizar) para no duplicar
    # "Python", "python" y "Pythón"
    clave: Mapped[str] = mapped_column(String(100), unique=True)
    categoria: Mapped[str | None] = mapped_column(String(50))


class PerfilHabilidad(Base):
    __tablename__ = "perfil_habilidades"

    perfil_id: Mapped[int] = mapped_column(
        ForeignKey("perfiles.id", ondelete="CASCADE"), primary_key=True
    )
    habilidad_id: Mapped[int] = mapped_column(
        ForeignKey("habilidades.id", ondelete="CASCADE"), primary_key=True
    )
    nivel: Mapped[NivelHabilidad] = mapped_column(
        enum_columna(NivelHabilidad), default=NivelHabilidad.INTERMEDIO
    )

    perfil: Mapped[Perfil] = relationship(back_populates="habilidades")
    habilidad: Mapped[Habilidad] = relationship()


class PreferenciasBusqueda(TimestampMixin, Base):
    """Filtros personales. Las listas se guardan como JSON para mantener el MVP sencillo."""

    __tablename__ = "preferencias_busqueda"

    id: Mapped[int] = mapped_column(primary_key=True)
    usuario_id: Mapped[int] = mapped_column(
        ForeignKey("usuarios.id", ondelete="CASCADE"), unique=True
    )
    palabras_clave: Mapped[list[str]] = mapped_column(JSON, default=list)
    palabras_excluidas: Mapped[list[str]] = mapped_column(JSON, default=list)
    sectores: Mapped[list[str]] = mapped_column(JSON, default=list)
    ubicaciones: Mapped[list[str]] = mapped_column(JSON, default=list)
    # Valores de Modalidad aceptados; lista vacía = cualquiera
    modalidades: Mapped[list[str]] = mapped_column(JSON, default=list)
    duracion_max_meses: Mapped[int | None] = mapped_column(Integer)

    usuario: Mapped[Usuario] = relationship(back_populates="preferencias")
