"""Esquemas del perfil, las habilidades y las preferencias de búsqueda."""
from datetime import datetime
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, EmailStr, Field, StringConstraints, field_validator

from app.models import Modalidad, NivelHabilidad
from app.utils.texto import lista_sin_repetidos

# Texto de una línea: sin espacios sobrantes en los extremos, no vacío
Linea = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)]
Palabra = Annotated[str, StringConstraints(strip_whitespace=True, max_length=100)]


class Entrada(BaseModel):
    """Base de los datos que llegan a la API: rechaza campos desconocidos (erratas)."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    @field_validator("*", mode="before")
    @classmethod
    def _texto_vacio_es_nulo(cls, valor):
        # Un campo de texto opcional enviado como "" se guarda como «sin dato»
        return None if isinstance(valor, str) and not valor.strip() else valor


# ── Perfil ────────────────────────────────────────────────────────────────


class Idioma(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    idioma: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=50)]
    nivel: Literal["A1", "A2", "B1", "B2", "C1", "C2", "nativo"]


class PerfilEntrada(Entrada):
    nombre: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=120)]
    email: EmailStr | None = None
    titulacion: Linea | None = None
    universidad: Linea | None = None
    anio_fin_estudios: int | None = Field(default=None, ge=1950, le=2100)
    experiencia: str | None = Field(default=None, max_length=10_000)
    idiomas: list[Idioma] = Field(default_factory=list, max_length=20)
    cv_texto: str | None = Field(default=None, max_length=50_000)


class HabilidadEntrada(Entrada):
    nombre: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)]
    nivel: NivelHabilidad = NivelHabilidad.INTERMEDIO
    categoria: Annotated[str, StringConstraints(max_length=50)] | None = None


class HabilidadSalida(BaseModel):
    nombre: str
    nivel: NivelHabilidad
    categoria: str | None


class PerfilSalida(BaseModel):
    nombre: str
    email: str | None
    titulacion: str | None
    universidad: str | None
    anio_fin_estudios: int | None
    experiencia: str | None
    idiomas: list[Idioma]
    cv_texto: str | None
    habilidades: list[HabilidadSalida]
    actualizado: datetime


# ── Preferencias ──────────────────────────────────────────────────────────

ListaPalabras = Annotated[list[Palabra], Field(default_factory=list, max_length=100)]


class PreferenciasEntrada(Entrada):
    palabras_clave: ListaPalabras
    palabras_excluidas: ListaPalabras
    sectores: ListaPalabras
    ubicaciones: ListaPalabras
    # Lista vacía = cualquier modalidad
    modalidades: list[Literal["presencial", "hibrida", "remota"]] = Field(default_factory=list)
    duracion_max_meses: int | None = Field(default=None, ge=1, le=36)

    @field_validator("palabras_clave", "palabras_excluidas", "sectores", "ubicaciones")
    @classmethod
    def _sin_repetidos(cls, valores: list[str]) -> list[str]:
        return lista_sin_repetidos(valores)

    @field_validator("modalidades")
    @classmethod
    def _modalidades_sin_repetidos(cls, valores: list[str]) -> list[str]:
        return list(dict.fromkeys(valores))


class PreferenciasSalida(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    palabras_clave: list[str]
    palabras_excluidas: list[str]
    sectores: list[str]
    ubicaciones: list[str]
    modalidades: list[Modalidad]
    duracion_max_meses: int | None
