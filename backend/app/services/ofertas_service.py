"""Consulta de las ofertas guardadas: filtros, preferencias del usuario, orden y páginas.

Los filtros exactos (estado, empresa, país, modalidad, fecha) se hacen en la base de
datos. Los de texto (búsqueda libre y preferencias) se hacen en Python, con la misma
comparación que el buscador actual: sin tildes ni mayúsculas y por palabras completas
(«intern» no coincide con «international»). Para unos miles de ofertas es de sobra
rápido; si algún día hay muchas más, se pueden pasar a la base de datos.
"""
import math

from buscador.filtros import contiene_alguna
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import (
    EjecucionBusqueda,
    EstadoOferta,
    Modalidad,
    Oferta,
    PreferenciasBusqueda,
)
from app.schemas.oferta import (
    FiltroEstado,
    FiltrosOfertas,
    OfertaResumen,
    Orden,
    PaginaOfertas,
    Recuento,
    ResumenOfertas,
)
from app.utils.texto import normalizar


def _consulta_base(f: FiltrosOfertas):
    consulta = select(Oferta)
    if f.estado is FiltroEstado.ACTIVAS:
        consulta = consulta.where(Oferta.estado == EstadoOferta.ACTIVA)
    elif f.estado is FiltroEstado.EXPIRADAS:
        consulta = consulta.where(Oferta.estado == EstadoOferta.EXPIRADA)
    if f.empresa:
        consulta = consulta.where(func.lower(Oferta.empresa).in_([e.lower() for e in f.empresa]))
    if f.pais:
        consulta = consulta.where(func.lower(Oferta.pais).in_([p.lower() for p in f.pais]))
    if f.modalidad:
        consulta = consulta.where(Oferta.modalidad.in_(f.modalidad))
    if f.publicada_desde:
        consulta = consulta.where(Oferta.fecha_publicacion >= f.publicada_desde)

    if f.orden is Orden.EMPRESA:
        return consulta.order_by(func.lower(Oferta.empresa), Oferta.titulo, Oferta.id)
    # Las que no tienen fecha van al final; a igual fecha, la que se vio antes por primera vez
    return consulta.order_by(
        Oferta.fecha_publicacion.is_(None),
        Oferta.fecha_publicacion.desc(),
        Oferta.primera_vez.desc(),
        Oferta.id.desc(),
    )


def _contiene_texto(oferta: Oferta, texto: str) -> bool:
    buscado = normalizar(texto)
    return any(
        buscado in normalizar(campo or "")
        for campo in (oferta.titulo, oferta.empresa, oferta.descripcion)
    )


def cumple_preferencias(oferta: Oferta, p: PreferenciasBusqueda) -> bool:
    """True si la oferta encaja con las preferencias. Lo desconocido no descarta."""
    if p.palabras_excluidas and contiene_alguna(oferta.titulo, p.palabras_excluidas):
        return False
    lugar = " ".join(t for t in (oferta.ubicacion, oferta.pais) if t)
    if p.ubicaciones and lugar and not contiene_alguna(lugar, p.ubicaciones):
        return False
    if (
        p.modalidades
        and oferta.modalidad is not Modalidad.DESCONOCIDA
        and oferta.modalidad.value not in p.modalidades
    ):
        return False
    return not (
        p.duracion_max_meses
        and oferta.duracion_meses
        and oferta.duracion_meses > p.duracion_max_meses
    )


def listar(
    db: Session, f: FiltrosOfertas, preferencias: PreferenciasBusqueda | None
) -> PaginaOfertas:
    ofertas = db.scalars(_consulta_base(f)).all()

    if f.q and f.q.strip():
        ofertas = [o for o in ofertas if _contiene_texto(o, f.q)]
    aplicar = f.usar_preferencias and preferencias is not None
    if aplicar:
        ofertas = [o for o in ofertas if cumple_preferencias(o, preferencias)]

    total = len(ofertas)
    inicio = (f.pagina - 1) * f.por_pagina
    return PaginaOfertas(
        total=total,
        pagina=f.pagina,
        por_pagina=f.por_pagina,
        paginas=math.ceil(total / f.por_pagina),
        preferencias_aplicadas=aplicar,
        ofertas=[
            OfertaResumen.model_validate(o) for o in ofertas[inicio : inicio + f.por_pagina]
        ],
    )


def obtener(db: Session, oferta_id: int) -> Oferta | None:
    return db.get(Oferta, oferta_id)


def _recuento(db: Session, columna) -> list[Recuento]:
    n = func.count(Oferta.id)
    filas = db.execute(
        select(columna, n)
        .where(Oferta.estado == EstadoOferta.ACTIVA, columna.is_not(None))
        .group_by(columna)
        .order_by(n.desc(), columna)
    )
    return [Recuento(nombre=nombre, ofertas=total) for nombre, total in filas]


def resumen(db: Session) -> ResumenOfertas:
    por_estado = dict(db.execute(select(Oferta.estado, func.count()).group_by(Oferta.estado)).all())
    return ResumenOfertas(
        activas=por_estado.get(EstadoOferta.ACTIVA, 0),
        expiradas=por_estado.get(EstadoOferta.EXPIRADA, 0),
        por_empresa=_recuento(db, Oferta.empresa),
        por_pais=_recuento(db, Oferta.pais),
    )


def ultimas_ejecuciones(db: Session, limite: int) -> list[EjecucionBusqueda]:
    consulta = select(EjecucionBusqueda).order_by(EjecucionBusqueda.id.desc()).limit(limite)
    return list(db.scalars(consulta))
