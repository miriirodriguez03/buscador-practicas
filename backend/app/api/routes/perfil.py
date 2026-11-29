"""Endpoints del perfil del usuario y de sus habilidades."""
from fastapi import APIRouter, Response, status

from app.api.deps import DbDep, UsuarioDep
from app.schemas.perfil import HabilidadEntrada, PerfilEntrada, PerfilSalida
from app.services import perfil_service

router = APIRouter(prefix="/perfil", tags=["perfil"])


@router.get("", response_model=PerfilSalida, summary="Ver mi perfil")
def ver_perfil(usuario: UsuarioDep) -> PerfilSalida:
    return perfil_service.a_salida(usuario)


@router.put("", response_model=PerfilSalida, summary="Crear o actualizar mi perfil")
def guardar_perfil(datos: PerfilEntrada, db: DbDep, response: Response) -> PerfilSalida:
    es_nuevo = perfil_service.obtener_usuario(db) is None
    usuario = perfil_service.guardar_perfil(db, datos)
    if es_nuevo:
        response.status_code = status.HTTP_201_CREATED
    return perfil_service.a_salida(usuario)


@router.put(
    "/habilidades", response_model=PerfilSalida, summary="Sustituir mis habilidades"
)
def reemplazar_habilidades(
    habilidades: list[HabilidadEntrada], usuario: UsuarioDep, db: DbDep
) -> PerfilSalida:
    usuario = perfil_service.reemplazar_habilidades(db, usuario, habilidades)
    return perfil_service.a_salida(usuario)


@router.delete(
    "",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Borrar todos mis datos personales",
    description="Borra perfil, habilidades, preferencias y estados de ofertas. "
    "Las ofertas recopiladas se conservan.",
)
def borrar_perfil(usuario: UsuarioDep, db: DbDep) -> None:
    perfil_service.borrar_datos(db, usuario)
