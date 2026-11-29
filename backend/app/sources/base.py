"""Formato común de las ofertas y interfaz de las fuentes."""
import re
from abc import ABC, abstractmethod
from collections.abc import Iterator
from dataclasses import dataclass, field
from datetime import date

from bs4 import BeautifulSoup

from app.models import Modalidad


@dataclass(frozen=True)
class ParametrosBusqueda:
    """Qué buscar en los portales y qué títulos aceptar como prácticas."""

    terminos: list[str]  # lo que se escribe en el buscador del portal
    palabras_titulo: list[str]  # el título debe contener alguna
    palabras_excluidas: list[str] = field(default_factory=list)  # y ninguna de estas


@dataclass(frozen=True)
class OfertaRecopilada:
    """Una oferta tal como la entrega cualquier fuente, lista para guardar."""

    fuente: str  # tipo de portal: "workday", "adzuna"…
    id_externo: str  # identificador único dentro de esa fuente
    empresa: str
    titulo: str
    url: str
    ubicacion: str | None = None
    pais: str | None = None
    descripcion: str | None = None
    modalidad: Modalidad = Modalidad.DESCONOCIDA
    fecha_publicacion: date | None = None
    fecha_exacta: bool = False  # False si se estimó a partir de "Posted 3 Days Ago"
    url_inscripcion: str | None = None


class Fuente(ABC):
    """Un portal de empleo de una empresa (o un agregador)."""

    tipo: str  # se guarda en Oferta.fuente

    def __init__(self, nombre: str):
        self.nombre = nombre

    @abstractmethod
    def recopilar(self) -> Iterator[OfertaRecopilada]:
        """Devuelve las ofertas de prácticas encontradas.

        Si el portal no se puede consultar, lanza una excepción (la ejecución de esa
        fuente se marca como fallida). Si solo falla la ficha de una oferta, la oferta
        se entrega igualmente con los datos del listado.
        """


# ── Utilidades para las fuentes ───────────────────────────────────────────

_MODALIDADES = [
    (re.compile(r"\bhybrid\b|\bh[ií]brid[oa]\b", re.I), Modalidad.HIBRIDA),
    (re.compile(r"\bremote\b|\bremot[oa]\b|\bteletrabajo\b|\bhome[- ]?office\b", re.I),
     Modalidad.REMOTA),
    (re.compile(r"\bon[- ]?site\b|\bin[- ]?office\b|\bpresencial\b", re.I), Modalidad.PRESENCIAL),
]


def detectar_modalidad(*textos: str | None) -> Modalidad:
    """Modalidad indicada en campos cortos: ubicación o tipo de puesto del portal.

    No se aplica al título ("Remote Monitoring Intern") ni a la descripción ("no remote
    work"): darían falsos positivos. La descripción la analizará la fase 4.
    """
    texto = " ".join(t for t in textos if t)
    for patron, modalidad in _MODALIDADES:
        if patron.search(texto):
            return modalidad
    return Modalidad.DESCONOCIDA


def html_a_texto(html: str | None) -> str | None:
    """Convierte la descripción HTML de una oferta en texto plano legible."""
    if not html or not html.strip():
        return None
    texto = BeautifulSoup(html, "html.parser").get_text("\n")
    lineas = [" ".join(linea.split()) for linea in texto.splitlines()]
    texto = "\n".join(linea for linea in lineas if linea)
    return texto or None
