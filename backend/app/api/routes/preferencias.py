"""Endpoints de las preferencias de búsqueda (los filtros personales)."""
from fastapi import APIRouter

from app.api.deps import DbDep, UsuarioDep
from app.schemas.perfil import PreferenciasEntrada, PreferenciasSalida
from app.services import perfil_service

router = APIRouter(prefix="/preferencias", tags=["preferencias"])


@router.get("", response_model=PreferenciasSalida, summary="Ver mis preferencias")
def ver_preferencias(usuario: UsuarioDep) -> PreferenciasSalida:
    if usuario.preferencias is None:
        return PreferenciasSalida.model_validate(PreferenciasEntrada())  # todo vacío
    return PreferenciasSalida.model_validate(usuario.preferencias)


@router.put("", response_model=PreferenciasSalida, summary="Guardar mis preferencias")
def guardar_preferencias(
    datos: PreferenciasEntrada, usuario: UsuarioDep, db: DbDep
) -> PreferenciasSalida:
    preferencias = perfil_service.guardar_preferencias(db, usuario, datos)
    return PreferenciasSalida.model_validate(preferencias)
