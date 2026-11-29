"""Endpoints para consultar las ofertas guardadas y las ejecuciones de búsqueda."""
from typing import Annotated

from fastapi import APIRouter, HTTPException, Query, status

from app.api.deps import DbDep
from app.schemas.oferta import (
    EjecucionSalida,
    FiltrosQuery,
    OfertaDetalle,
    PaginaOfertas,
    ResumenOfertas,
)
from app.services import ofertas_service, perfil_service

router = APIRouter(tags=["ofertas"])


@router.get(
    "/ofertas",
    response_model=PaginaOfertas,
    summary="Buscar entre las ofertas guardadas",
    description=(
        "Por defecto muestra las activas, las más recientes primero, aplicando tus "
        "preferencias (ubicaciones, palabras excluidas, modalidades y duración máxima). "
        "Las ofertas que no indican modalidad o duración no se descartan. Para varias "
        "empresas o países, repite el parámetro: `?pais=Spain&pais=Germany`."
    ),
)
def listar_ofertas(filtros: FiltrosQuery, db: DbDep) -> PaginaOfertas:
    usuario = perfil_service.obtener_usuario(db)
    preferencias = usuario.preferencias if usuario else None
    return ofertas_service.listar(db, filtros, preferencias)


# Va antes que /ofertas/{oferta_id}: si no, "resumen" se tomaría como un id
@router.get(
    "/ofertas/resumen",
    response_model=ResumenOfertas,
    summary="Cuántas ofertas hay por empresa y por país",
)
def resumen_ofertas(db: DbDep) -> ResumenOfertas:
    return ofertas_service.resumen(db)


@router.get("/ofertas/{oferta_id}", response_model=OfertaDetalle, summary="Ver una oferta")
def ver_oferta(oferta_id: int, db: DbDep) -> OfertaDetalle:
    oferta = ofertas_service.obtener(db, oferta_id)
    if oferta is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "No existe ninguna oferta con ese id.")
    return OfertaDetalle.model_validate(oferta)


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
