"""Agrupa los routers de la API bajo el prefijo /api."""
from fastapi import APIRouter

from app.api.routes import health

api_router = APIRouter(prefix="/api")
api_router.include_router(health.router)
