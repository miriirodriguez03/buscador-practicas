# Backend — API del Buscador de Prácticas

API en FastAPI de la nueva aplicación (perfil, ofertas, compatibilidad). Convive con
el buscador actual (`src/buscador/`), que sigue funcionando igual desde el PC.

## Requisitos

- Python 3.12 o superior
- [uv](https://docs.astral.sh/uv/) — Windows: `winget install astral-sh.uv`

## Puesta en marcha

```powershell
cd backend
uv sync                      # crea .venv e instala las dependencias exactas de uv.lock
copy .env.example .env       # (Linux/macOS: cp .env.example .env)
uv run uvicorn app.main:app --reload
```

- Estado: <http://127.0.0.1:8000/api/health>
- Documentación interactiva: <http://127.0.0.1:8000/docs>

## Tests y estilo

```powershell
uv run pytest
uv run ruff check .
```

## Configuración

Variables con prefijo `BP_` (ver `.env.example`):

| Variable | Por defecto | Para qué sirve |
|---|---|---|
| `BP_ENVIRONMENT` | `development` | `development`, `test` o `production` |
| `BP_LOG_LEVEL` | `INFO` | Nivel de detalle de los logs |
| `BP_DATABASE_URL` | `sqlite:///./data/practicas.db` | Base de datos (PostgreSQL en el futuro) |
| `BP_CORS_ORIGINS` | `["http://localhost:5173"]` | Orígenes del frontend que pueden llamar a la API |

## Estructura

```
app/
  main.py            crea la aplicación (create_app) y registra los routers
  core/config.py     configuración por variables de entorno
  core/logging.py    formato común de los logs
  api/routes/        endpoints (de momento, /api/health)
tests/               tests con pytest + TestClient
```
