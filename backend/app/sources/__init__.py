"""Fuentes de ofertas (conectores).

Cada fuente entrega las ofertas en el mismo formato (`OfertaRecopilada`), sea cual sea
el portal. Para añadir un portal nuevo se crea una subclase de `Fuente` y se registra
en `crear_fuente`.
"""
from datetime import date

from buscador.config import Empresa
from buscador.http import ClienteHttp

from app.sources.base import Fuente, OfertaRecopilada, ParametrosBusqueda
from app.sources.workday import FuenteWorkdayApp


def crear_fuente(
    empresa: Empresa,
    cliente: ClienteHttp,
    parametros: ParametrosBusqueda,
    hoy: date,
    max_por_termino: int = 100,
) -> Fuente:
    """Elige la fuente según la dirección del portal. ValueError si ninguna la entiende."""
    if "myworkdayjobs.com" in (empresa.url or ""):
        return FuenteWorkdayApp(
            empresa.nombre, empresa.url, cliente, parametros, hoy, max_por_termino
        )
    raise ValueError("la dirección no es de ningún portal conocido (de momento, solo Workday)")


__all__ = ["Fuente", "FuenteWorkdayApp", "OfertaRecopilada", "ParametrosBusqueda", "crear_fuente"]
