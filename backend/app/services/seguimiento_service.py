"""Seguimiento de ofertas: lo que el usuario hace con cada una (guardar, aplicar…) y sus notas.

Una oferta sin fila en `usuario_ofertas` cuenta como «nueva». La fila se crea la primera
vez que el usuario cambia su estado o escribe una nota; así la recopilación no tiene que
saber nada del usuario y no se guardan miles de filas vacías.
"""
from sqlalchemy import and_, func, select
from sqlalchemy.orm import Session

from app.models import EstadoOferta, EstadoUsuarioOferta, Oferta, Usuario, UsuarioOferta
from app.schemas.oferta import Seguimiento, SeguimientoEntrada


def de_usuario(db: Session, usuario: Usuario | None) -> dict[int, UsuarioOferta]:
    """Los seguimientos del usuario por id de oferta (vacío si aún no hay usuario)."""
    if usuario is None:
        return {}
    consulta = select(UsuarioOferta).where(UsuarioOferta.usuario_id == usuario.id)
    return {uo.oferta_id: uo for uo in db.scalars(consulta)}


def estado_de(seguimiento: UsuarioOferta | None) -> EstadoUsuarioOferta:
    return seguimiento.estado if seguimiento else EstadoUsuarioOferta.NUEVA


def a_salida(seguimiento: UsuarioOferta | None) -> Seguimiento:
    if seguimiento is None:
        return Seguimiento()
    return Seguimiento(
        estado=seguimiento.estado,
        notas=seguimiento.notas,
        actualizado=seguimiento.updated_at,
    )


def actualizar(
    db: Session, usuario: Usuario, oferta: Oferta, datos: SeguimientoEntrada
) -> UsuarioOferta:
    """Cambia solo los campos enviados; crea el seguimiento si la oferta aún era «nueva»."""
    seguimiento = db.scalar(
        select(UsuarioOferta).where(
            UsuarioOferta.usuario_id == usuario.id, UsuarioOferta.oferta_id == oferta.id
        )
    )
    if seguimiento is None:
        seguimiento = UsuarioOferta(
            usuario_id=usuario.id, oferta_id=oferta.id, estado=EstadoUsuarioOferta.NUEVA
        )
        db.add(seguimiento)

    if "estado" in datos.model_fields_set:
        seguimiento.estado = datos.estado
    if "notas" in datos.model_fields_set:
        seguimiento.notas = datos.notas  # None (o "") borra la nota
    db.commit()
    return seguimiento


def recuento(db: Session, usuario: Usuario | None) -> dict[EstadoUsuarioOferta, int]:
    """Ofertas activas en cada estado de seguimiento, con todos los estados (aunque sea 0)."""
    usuario_id = usuario.id if usuario else None
    estado = func.coalesce(UsuarioOferta.estado, EstadoUsuarioOferta.NUEVA.value)
    filas = db.execute(
        select(estado, func.count(Oferta.id))
        .select_from(Oferta)
        .outerjoin(
            UsuarioOferta,
            and_(UsuarioOferta.oferta_id == Oferta.id, UsuarioOferta.usuario_id == usuario_id),
        )
        .where(Oferta.estado == EstadoOferta.ACTIVA)
        .group_by(estado)
    )
    totales = {EstadoUsuarioOferta(valor): n for valor, n in filas}
    return {e: totales.get(e, 0) for e in EstadoUsuarioOferta}
