"""Portales Workday (*.myworkdayjobs.com) para la app.

Reutiliza el buscador actual (`src/buscador`): la búsqueda paginada de
`FuenteWorkday`, el cliente HTTP con pausas y reintentos y el filtro por título.
Lo que añade es leer de la ficha los datos que la app necesita además de la
ubicación: la descripción del puesto, el país y la modalidad.
"""
import logging
from collections.abc import Iterator
from datetime import date

import requests
from buscador.fechas import estimar_fecha, fecha_iso_valida
from buscador.filtros import contiene_alguna, pasa_titulo
from buscador.fuentes.workday import FuenteWorkday
from buscador.http import ClienteHttp
from buscador.modelos import Resultado

from app.sources.base import (
    Fuente,
    OfertaRecopilada,
    ParametrosBusqueda,
    detectar_modalidad,
    html_a_texto,
)

logger = logging.getLogger(__name__)


class FuenteWorkdayApp(Fuente):
    tipo = "workday"

    def __init__(
        self,
        nombre: str,
        url: str,
        cliente: ClienteHttp,
        parametros: ParametrosBusqueda,
        hoy: date,
        max_por_termino: int = 100,
    ):
        super().__init__(nombre)
        self._workday = FuenteWorkday(nombre, url, cliente, max_por_termino=max_por_termino)
        self._cliente = cliente
        self._parametros = parametros
        self._hoy = hoy

    def recopilar(self) -> Iterator[OfertaRecopilada]:
        p = self._parametros
        # Si el portal no responde, esto lanza la excepción: la fuente entera falla.
        resultados = self._workday.buscar(p.terminos)
        for resultado in resultados:
            # Solo prácticas: así no se abre la ficha de miles de ofertas que no interesan
            if not pasa_titulo(resultado.titulo, p.palabras_titulo, p.palabras_excluidas):
                continue
            ficha = self._ficha(resultado)
            self._workday.pausa()
            yield self._a_oferta(resultado, ficha)

    def _ficha(self, resultado: Resultado) -> dict:
        """Datos de la ficha de la oferta, o {} si no se pudo abrir."""
        try:
            respuesta = self._cliente.peticion("GET", f"{self._workday._api}{resultado.ruta}")
            return respuesta.json().get("jobPostingInfo") or {}
        except (requests.RequestException, ValueError) as error:
            logger.warning(
                "%s: no se pudo abrir la ficha %s (%s)", self.nombre, resultado.url, error
            )
            return {}

    def _a_oferta(self, resultado: Resultado, ficha: dict) -> OfertaRecopilada:
        wd = self._workday
        pais = (ficha.get("country") or {}).get("descriptor") or None

        # Ubicación completa (principal + adicionales); si no hay ficha, la del listado
        trozos = [ficha.get("location", "")]
        for extra in ficha.get("additionalLocations") or []:
            trozos.append(extra if isinstance(extra, str) else str(extra.get("descriptor", "")))
        texto = ", ".join(t for t in trozos if t)
        # El país solo se añade si no aparece ya ("Madrid, Spain" y no "Madrid, Spain, Spain")
        if pais and not contiene_alguna(texto, [pais]):
            texto = ", ".join(t for t in (texto, pais) if t)
        ubicacion = texto or resultado.ubicacion or None

        # startDate es la fecha exacta de publicación; si no está, se estima del listado
        fecha_exacta = fecha_iso_valida(ficha.get("startDate"))
        fecha = fecha_exacta or estimar_fecha(resultado.publicada, self._hoy.isoformat())

        return OfertaRecopilada(
            fuente=self.tipo,
            id_externo=f"{wd.tenant}/{wd.portal}{resultado.ruta}"[:255],
            empresa=self.nombre,
            titulo=ficha.get("title") or resultado.titulo,
            url=resultado.url,
            ubicacion=ubicacion,
            pais=pais,
            descripcion=html_a_texto(ficha.get("jobDescription")),
            # No se usa el título: "Intern Remote Monitoring Support" no es teletrabajo
            modalidad=detectar_modalidad(ficha.get("remoteType"), resultado.ubicacion),
            fecha_publicacion=date.fromisoformat(fecha) if fecha else None,
            fecha_exacta=bool(fecha_exacta),
            url_inscripcion=ficha.get("externalUrl") or resultado.url,
        )
