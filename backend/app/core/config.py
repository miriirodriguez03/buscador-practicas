"""Configuración de la aplicación a partir de variables de entorno.

Los valores se leen, por orden de prioridad, de:
1. Variables de entorno del sistema (prefijo ``BP_``, p. ej. ``BP_ENVIRONMENT``).
2. El archivo ``backend/.env`` (no se sube a Git; copia ``.env.example``).
3. Los valores por defecto definidos aquí.
"""
from functools import lru_cache
from typing import Literal

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_prefix="BP_",
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "Buscador Automático de Prácticas"
    environment: Literal["development", "test", "production"] = "development"
    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR"] = "INFO"

    # SQLite en local; para PostgreSQL bastará con cambiar esta URL.
    database_url: str = "sqlite:///./data/practicas.db"

    # Orígenes que pueden llamar a la API desde el navegador (el frontend de Vite).
    # En .env se escribe como lista JSON: BP_CORS_ORIGINS=["http://localhost:5173"]
    cors_origins: list[str] = Field(default_factory=lambda: ["http://localhost:5173"])


@lru_cache
def get_settings() -> Settings:
    """Devuelve la configuración (se lee una sola vez y se reutiliza)."""
    return Settings()
