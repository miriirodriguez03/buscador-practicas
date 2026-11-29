"""Guarda en la base de datos las ofertas que entregan las fuentes."""
import logging
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.base import ahora_utc
from app.models import EjecucionBusqueda, EstadoEjecucion, EstadoOferta, Modalidad, Oferta
from app.pipeline.huella import calcular_huella
from app.sources.base import Fuente, OfertaRecopilada

logger = logging.getLogger(__name__)


@dataclass
class ResumenIngesta:
    encontradas: int = 0
    nuevas: int = 0
    actualizadas: int = 0


def _actualizar(oferta: Oferta, datos: OfertaRecopilada, ahora: datetime) -> None:
    """Refresca una oferta existente sin perder información que ya se tenía."""
    oferta.empresa = datos.empresa
    oferta.titulo = datos.titulo
    oferta.url = datos.url
    oferta.huella = calcular_huella(datos.empresa, datos.titulo, datos.ubicacion)
    oferta.ultima_vez = ahora
    oferta.estado = EstadoOferta.ACTIVA  # si había expirado y vuelve a aparecer

    # Estos datos vienen de la ficha: si esta vez no se pudo abrir, se conserva lo anterior
    for campo in ("ubicacion", "pais", "descripcion", "url_inscripcion"):
        valor = getattr(datos, campo)
        if valor:
            setattr(oferta, campo, valor)
    if datos.modalidad is not Modalidad.DESCONOCIDA:
        oferta.modalidad = datos.modalidad
    # Una fecha exacta nunca se sustituye por una estimada
    if datos.fecha_publicacion and (datos.fecha_exacta or not oferta.fecha_exacta):
        oferta.fecha_publicacion = datos.fecha_publicacion
        oferta.fecha_exacta = datos.fecha_exacta


def _nueva(datos: OfertaRecopilada, ahora: datetime) -> Oferta:
    return Oferta(
        fuente=datos.fuente,
        id_externo=datos.id_externo,
        huella=calcular_huella(datos.empresa, datos.titulo, datos.ubicacion),
        empresa=datos.empresa,
        titulo=datos.titulo,
        descripcion=datos.descripcion,
        ubicacion=datos.ubicacion,
        pais=datos.pais,
        modalidad=datos.modalidad,
        url=datos.url,
        url_inscripcion=datos.url_inscripcion,
        fecha_publicacion=datos.fecha_publicacion,
        fecha_exacta=datos.fecha_exacta,
        primera_vez=ahora,
        ultima_vez=ahora,
        estado=EstadoOferta.ACTIVA,
    )


def guardar_ofertas(
    db: Session, ofertas: Iterable[OfertaRecopilada], ahora: datetime
) -> ResumenIngesta:
    """Inserta las ofertas nuevas y actualiza las que ya existían (misma fuente e id).

    No hace commit: quien llama decide si se confirma todo o nada.
    """
    resumen = ResumenIngesta()
    vistas: dict[tuple[str, str], Oferta] = {}  # por si una oferta llega dos veces
    for datos in ofertas:
        resumen.encontradas += 1
        clave = (datos.fuente, datos.id_externo)
        oferta = vistas.get(clave) or db.scalar(
            select(Oferta).where(
                Oferta.fuente == datos.fuente, Oferta.id_externo == datos.id_externo
            )
        )
        if oferta is None:
            oferta = _nueva(datos, ahora)
            db.add(oferta)
            resumen.nuevas += 1
        else:
            if clave not in vistas:
                resumen.actualizadas += 1
            _actualizar(oferta, datos, ahora)
        vistas[clave] = oferta
    return resumen


def ejecutar_fuente(db: Session, fuente: Fuente) -> EjecucionBusqueda:
    """Recopila una fuente, guarda sus ofertas y lo anota en `ejecuciones_busqueda`.

    Es todo o nada por fuente: si falla a mitad, no se guarda ninguna de sus ofertas
    y la ejecución queda como fallida con el motivo.
    """
    ejecucion = EjecucionBusqueda(fuente=f"{fuente.tipo}:{fuente.nombre}"[:50])
    db.add(ejecucion)
    db.commit()

    try:
        resumen = guardar_ofertas(db, fuente.recopilar(), ahora_utc())
    except Exception as error:  # cualquier fallo del portal se registra, no detiene el resto
        db.rollback()
        logger.warning("%s: no se pudo consultar (%s)", fuente.nombre, error)
        ejecucion.estado = EstadoEjecucion.FALLIDA
        ejecucion.error = f"{type(error).__name__}: {error}"[:2000]
    else:
        ejecucion.estado = EstadoEjecucion.COMPLETADA
        ejecucion.ofertas_encontradas = resumen.encontradas
        ejecucion.ofertas_nuevas = resumen.nuevas
    ejecucion.fin = ahora_utc()
    db.commit()
    return ejecucion
