"""Agrupa los routers de la API bajo el prefijo /api."""
from fastapi import APIRouter

from app.api.routes import health, perfil, preferencias

api_router = APIRouter(prefix="/api")
api_router.include_router(health.router)
api_router.include_router(perfil.router)
api_router.include_router(preferencias.router)
