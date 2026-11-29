"""Esquemas de las ofertas y de las ejecuciones de búsqueda."""
from datetime import date, datetime
from enum import StrEnum
from typing import Annotated

from fastapi import Query
from pydantic import BaseModel, ConfigDict, Field

from app.models import EstadoEjecucion, EstadoOferta, Modalidad


class FiltroEstado(StrEnum):
    ACTIVAS = "activas"
    EXPIRADAS = "expiradas"
    TODAS = "todas"


class Orden(StrEnum):
    RECIENTES = "recientes"  # por fecha de publicación, las más nuevas primero
    EMPRESA = "empresa"


class FiltrosOfertas(BaseModel):
    """Parámetros de GET /api/ofertas (van en la URL: ?pais=Spain&pais=Germany)."""

    model_config = ConfigDict(extra="forbid")

    q: str | None = Field(
        None, max_length=100, description="Texto en el título, la empresa o la descripción"
    )
    empresa: list[str] = Field(default_factory=list, description="Una o varias empresas")
    pais: list[str] = Field(default_factory=list, description="Uno o varios países (en inglés)")
    modalidad: list[Modalidad] = Field(default_factory=list)
    publicada_desde: date | None = Field(None, description="AAAA-MM-DD")
    estado: FiltroEstado = FiltroEstado.ACTIVAS
    usar_preferencias: bool = Field(
        True,
        description="Aplicar tus ubicaciones, palabras excluidas, modalidades y duración máxima",
    )
    orden: Orden = Orden.RECIENTES
    pagina: int = Field(1, ge=1)
    por_pagina: int = Field(20, ge=1, le=100)


# Para declararlo en el endpoint: los campos de lista se leen de la URL repetidos
FiltrosQuery = Annotated[FiltrosOfertas, Query()]


class OfertaResumen(BaseModel):
    """Lo que se muestra de cada oferta en una lista."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    empresa: str
    titulo: str
    ubicacion: str | None
    pais: str | None
    modalidad: Modalidad
    duracion_meses: int | None
    fecha_publicacion: date | None
    fecha_exacta: bool
    estado: EstadoOferta
    url: str
    url_inscripcion: str | None
    primera_vez: datetime


class OfertaDetalle(OfertaResumen):
    fuente: str
    descripcion: str | None
    requisitos: str | None
    ultima_vez: datetime


class PaginaOfertas(BaseModel):
    total: int  # ofertas que cumplen los filtros (todas las páginas)
    pagina: int
    por_pagina: int
    paginas: int
    preferencias_aplicadas: bool  # False si se pidió no usarlas o aún no hay perfil
    ofertas: list[OfertaResumen]


class Recuento(BaseModel):
    nombre: str
    ofertas: int


class ResumenOfertas(BaseModel):
    activas: int
    expiradas: int
    por_empresa: list[Recuento]  # solo activas, de más a menos
    por_pais: list[Recuento]


class EjecucionSalida(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    fuente: str
    inicio: datetime
    fin: datetime | None
    estado: EstadoEjecucion
    ofertas_encontradas: int
    ofertas_nuevas: int
    error: str | None
