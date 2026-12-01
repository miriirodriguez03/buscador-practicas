"""Endpoints para consultar las ofertas guardadas y las ejecuciones de búsqueda."""
from typing import Annotated

from fastapi import APIRouter, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.api.deps import DbDep, UsuarioDep
from app.models import Oferta
from app.schemas.oferta import (
    EjecucionSalida,
    FiltrosQuery,
    OfertaDetalle,
    PaginaOfertas,
    ResumenOfertas,
    Seguimiento,
    SeguimientoEntrada,
)
from app.services import ofertas_service, perfil_service, seguimiento_service

router = APIRouter(tags=["ofertas"])


def _oferta_o_404(db: Session, oferta_id: int) -> Oferta:
    oferta = ofertas_service.obtener(db, oferta_id)
    if oferta is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "No existe ninguna oferta con ese id.")
    return oferta


@router.get(
    "/ofertas",
    response_model=PaginaOfertas,
    summary="Buscar entre las ofertas guardadas",
    description=(
        "Por defecto muestra las activas, las más recientes primero, aplicando tus "
        "preferencias (ubicaciones, palabras excluidas, modalidades y duración máxima). "
        "Las ofertas que no indican modalidad o duración no se descartan. Las que has "
        "descartado no aparecen salvo que lo pidas con `seguimiento=descartada`. Para "
        "varios valores, repite el parámetro: `?pais=Spain&pais=Germany`."
    ),
)
def listar_ofertas(filtros: FiltrosQuery, db: DbDep) -> PaginaOfertas:
    return ofertas_service.listar(db, filtros, perfil_service.obtener_usuario(db))


# Va antes que /ofertas/{oferta_id}: si no, "resumen" se tomaría como un id
@router.get(
    "/ofertas/resumen",
    response_model=ResumenOfertas,
    summary="Cuántas ofertas activas hay por empresa, por país y por estado de seguimiento",
)
def resumen_ofertas(db: DbDep) -> ResumenOfertas:
    return ofertas_service.resumen(db, perfil_service.obtener_usuario(db))


@router.get("/ofertas/{oferta_id}", response_model=OfertaDetalle, summary="Ver una oferta")
def ver_oferta(oferta_id: int, db: DbDep) -> OfertaDetalle:
    oferta = _oferta_o_404(db, oferta_id)
    return ofertas_service.a_detalle(db, oferta, perfil_service.obtener_usuario(db))


@router.patch(
    "/ofertas/{oferta_id}/seguimiento",
    response_model=Seguimiento,
    summary="Marcar una oferta (guardada, pendiente, aplicada…) o escribir notas",
    description=(
        "Solo cambia lo que envíes: `{\"estado\": \"aplicada\"}`, `{\"notas\": \"...\"}` o "
        "ambos. `\"notas\": \"\"` borra la nota. Estados: nueva, guardada, pendiente, "
        "aplicada y descartada."
    ),
)
def actualizar_seguimiento(
    oferta_id: int, datos: SeguimientoEntrada, usuario: UsuarioDep, db: DbDep
) -> Seguimiento:
    oferta = _oferta_o_404(db, oferta_id)
    seguimiento = seguimiento_service.actualizar(db, usuario, oferta, datos)
    return seguimiento_service.a_salida(seguimiento)


@router.get(
    "/ejecuciones",
    response_model=list[EjecucionSalida],
    summary="Últimas búsquedas realizadas",
    description="Una fila por empresa y búsqueda, de la más reciente a la más antigua.",
)
def ultimas_ejecuciones(
    db: DbDep, limite: Annotated[int, Query(ge=1, le=200)] = 20
) -> list[EjecucionSalida]:
    return [
        EjecucionSalida.model_validate(e) for e in ofertas_service.ultimas_ejecuciones(db, limite)
    ]
