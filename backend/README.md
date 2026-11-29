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
uv run alembic upgrade head  # crea/actualiza la base de datos en data/practicas.db
uv run uvicorn app.main:app --reload
```

- Estado (API y base de datos): <http://127.0.0.1:8000/api/health>
- Documentación interactiva: <http://127.0.0.1:8000/docs>

## Tests y estilo

```powershell
uv run pytest
uv run ruff check .
```

## Base de datos y migraciones

Las tablas se definen en `app/models/` y se crean con **migraciones de Alembic**
(`alembic/versions/`), que se guardan en Git. Cada vez que cambies un modelo:

```powershell
uv run alembic revision --autogenerate -m "añade columna X"   # genera la migración
# revisa el archivo generado en alembic/versions/
uv run alembic upgrade head                                    # la aplica
```

Si se te olvida crear la migración, el test `test_migraciones.py` falla y lo indica.
Para empezar de cero en local basta con borrar `data/practicas.db` y volver a
ejecutar `uv run alembic upgrade head`.

| Tabla | Contenido |
|---|---|
| `usuarios`, `perfiles` | Datos personales, estudios, experiencia, idiomas, texto del CV |
| `habilidades`, `perfil_habilidades` | Catálogo de habilidades y nivel de cada una en el perfil |
| `preferencias_busqueda` | Palabras clave y excluidas, sectores, ubicaciones, modalidades, duración |
| `ofertas` | Ofertas de todas las fuentes (única por `fuente` + `id_externo`) |
| `usuario_ofertas` | Estado de cada oferta para el usuario y puntuación de compatibilidad (0-100) |
| `ejecuciones_busqueda` | Registro de cada búsqueda: inicio, fin, resultado y errores |

Las fechas se guardan siempre en UTC.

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
  api/deps.py        dependencias comunes (configuración, sesión de base de datos)
  api/routes/        endpoints (de momento, /api/health)
  db/                motor, sesiones, clase base y tipo de fecha UTC
  models/            tablas (usuario.py, oferta.py) y valores permitidos (enums.py)
alembic/             migraciones de la base de datos
tests/               tests con pytest + TestClient
```
