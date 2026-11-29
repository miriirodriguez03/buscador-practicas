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

## Endpoints

La app es de un solo usuario: el perfil es siempre «el tuyo» y no lleva id en la ruta.
Todos se pueden probar desde <http://127.0.0.1:8000/docs> («Try it out»).

| Método | Ruta | Qué hace |
|---|---|---|
| `GET` | `/api/health` | Estado de la API y de la base de datos |
| `GET` | `/api/perfil` | Ver el perfil (404 si aún no existe) |
| `PUT` | `/api/perfil` | Crear (201) o actualizar (200) el perfil; solo `nombre` es obligatorio |
| `PUT` | `/api/perfil/habilidades` | Sustituir la lista de habilidades (`nombre`, `nivel`, `categoria`) |
| `DELETE` | `/api/perfil` | Borrar todos los datos personales (las ofertas se conservan) |
| `GET` / `PUT` | `/api/preferencias` | Ver y guardar los filtros de búsqueda |

- Las habilidades escritas de distinta forma («Python», «pythón ») cuentan como una
  sola y se muestran como se escribieron la primera vez.
- En las preferencias se quitan los repetidos y los vacíos; `modalidades` acepta
  `presencial`, `hibrida` y `remota` (lista vacía = cualquiera).
- Los datos no válidos devuelven 422 indicando el campo y el motivo; los campos
  desconocidos también se rechazan, para detectar erratas.

## Base de datos y migraciones

Las tablas se definen en `app/models/` y se crean con **migraciones de Alembic**
(`alembic/versions/`), que se guardan en Git. Cada vez que cambies un modelo:

```powershell
uv run alembic revision --autogenerate -m "añade columna X"   # genera la migración
# revisa el archivo generado en alembic/versions/
uv run alembic upgrade head                                    # la aplica
```

Revisa siempre lo generado: si añades una columna obligatoria a una tabla con datos,
hay que rellenarla antes de hacerla obligatoria (ver la migración
`clave_normalizada_en_habilidades` como ejemplo).

Si se te olvida crear la migración, el test `test_migraciones.py` falla y lo indica.
Para empezar de cero en local basta con borrar `data/practicas.db` y volver a
ejecutar `uv run alembic upgrade head`.

| Tabla | Contenido |
|---|---|
| `usuarios`, `perfiles` | Datos personales, estudios, experiencia, idiomas, texto del CV |
| `habilidades`, `perfil_habilidades` | Catálogo de habilidades (`clave` normalizada única) y nivel de cada una en el perfil |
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
  api/routes/        endpoints: health, perfil, preferencias
  schemas/           qué acepta y devuelve la API, y cómo se valida (Pydantic)
  services/          lógica de negocio (perfil_service.py)
  utils/texto.py     limpieza y normalización de textos
  db/                motor, sesiones, clase base y tipo de fecha UTC
  models/            tablas (usuario.py, oferta.py) y valores permitidos (enums.py)
alembic/             migraciones de la base de datos
tests/               tests con pytest + TestClient
```
