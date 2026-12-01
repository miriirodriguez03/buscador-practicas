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
uv run uvicorn app.main:app --reload --reload-dir app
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
| `GET` | `/api/ofertas` | Buscar entre las ofertas guardadas (filtros, orden y páginas) |
| `GET` | `/api/ofertas/{id}` | Una oferta completa, con la descripción del puesto |
| `PATCH` | `/api/ofertas/{id}/seguimiento` | Marcar una oferta (guardada, pendiente, aplicada…) o escribir notas |
| `GET` | `/api/ofertas/resumen` | Ofertas activas por empresa, por país y por estado de seguimiento |
| `GET` | `/api/ejecuciones` | Últimas búsquedas: resultado y errores por empresa |

- Las habilidades escritas de distinta forma («Python», «pythón ») cuentan como una
  sola y se muestran como se escribieron la primera vez.
- En las preferencias se quitan los repetidos y los vacíos; `modalidades` acepta
  `presencial`, `hibrida` y `remota` (lista vacía = cualquiera).
- `/api/ofertas` muestra por defecto las **activas**, las más recientes primero, y
  aplica tus **preferencias**: ubicaciones (en la ubicación o el país), palabras
  excluidas (en el título), modalidades y duración máxima. Lo que una oferta no indica
  (modalidad, duración, ubicación) no la descarta. `usar_preferencias=false` lo
  muestra todo. Filtros: `q` (texto en título, empresa o descripción, sin importar
  tildes), `empresa`, `pais`, `modalidad`, `publicada_desde`, `estado`
  (`activas`/`expiradas`/`todas`), `seguimiento`, `orden` (`recientes`/`empresa`),
  `pagina` y `por_pagina`. Para varios valores se repite el parámetro:
  `?pais=Spain&pais=Germany`.
- **Seguimiento:** cada oferta tiene para ti un estado — `nueva`, `guardada`,
  `pendiente`, `aplicada` o `descartada` — y unas notas. Una oferta que no has tocado
  es `nueva`. Con `PATCH /api/ofertas/{id}/seguimiento` solo cambia lo que envíes
  (`{"estado": "aplicada"}`, `{"notas": "..."}` o ambos); `"notas": ""` borra la nota.
  Las **descartadas no aparecen** en `/api/ofertas` salvo que las pidas con
  `?seguimiento=descartada`. Volver a recopilar no cambia tu seguimiento, y
  `DELETE /api/perfil` lo borra. El recuento `por_seguimiento` del resumen cuenta solo
  ofertas activas y sin aplicar tus preferencias.
- Las *palabras clave* de las preferencias no filtran: ya se usaron al recopilar
  (qué es una práctica) y en la fase 4 servirán para ordenar por relevancia.
- Los datos no válidos devuelven 422 indicando el campo y el motivo; los campos
  desconocidos también se rechazan, para detectar erratas.

## Recopilar ofertas

```powershell
uv run python -m app.recopilar                       # todas las empresas de config.yaml
uv run python -m app.recopilar --empresa Philips     # solo algunas (se puede repetir)
```

Lee las empresas, los términos de búsqueda y los filtros de título del `config.yaml`
del repositorio, y guarda las prácticas en la base de datos de la app. **No crea
issues ni modifica `ofertas_vistas.csv`**: eso sigue haciéndolo `buscar_ofertas.py`.

- Reutiliza el código del buscador actual (`src/buscador`): búsqueda en Workday,
  pausas entre peticiones, reintentos ante errores 429/5xx y filtro por título.
- De cada oferta guarda además la **descripción del puesto**, el país y la modalidad
  (si el portal la indica en la ubicación o en su campo de tipo de puesto).
- Si una oferta ya estaba, se actualiza (sin duplicarla ni perder datos); si había
  caducado y vuelve a aparecer, se marca de nuevo como activa.
- Cada empresa queda anotada en `ejecuciones_busqueda` (completada o fallida, con el
  motivo). Si una empresa falla, no se guarda nada de ella y se sigue con las demás.
- Como Workday bloquea los servidores en la nube, hay que ejecutarlo desde tu PC.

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
| `usuario_ofertas` | Seguimiento de cada oferta (estado y notas) y puntuación de compatibilidad (0-100); sin fila = «nueva» |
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
  api/routes/        endpoints: health, perfil, preferencias, ofertas
  schemas/           qué acepta y devuelve la API, y cómo se valida (Pydantic)
  services/          lógica de negocio (perfil, ingesta y consulta de ofertas)
  sources/           fuentes de ofertas: formato común (base.py) y Workday
  pipeline/          procesado de ofertas (huella para detectar duplicados)
  recopilar.py       comando para buscar ofertas y guardarlas
  utils/texto.py     limpieza y normalización de textos
  db/                motor, sesiones, clase base y tipo de fecha UTC
  models/            tablas (usuario.py, oferta.py) y valores permitidos (enums.py)
alembic/             migraciones de la base de datos
tests/               tests con pytest + TestClient; las fuentes se prueban con las
                     respuestas reales de Workday grabadas en ../tests/fixtures/
```
