# CLAUDE.md — Buscador Automático de Prácticas

Instrucciones para Claude Code. Léelas al empezar cada sesión.

## Quién soy y cómo trabajar conmigo

- Soy Miriam, estudiante del Máster en Ingeniería Biomecánica y Dispositivos Médicos (UC3M).
  Busco prácticas en **tecnología médica y farmacéuticas** (España, Alemania, Países Bajos, Suiza).
- **Háblame siempre en español.** Código, nombres de tablas, columnas, variables y mensajes
  también en español (coherente con `src/buscador/`).
- No soy desarrolladora profesional: explica qué vas a hacer antes de hacerlo, en pasos cortos,
  y cómo comprobar que funciona. Si algo requiere que yo actúe (merge, comandos), dímelo
  paso a paso.
- Trabajo en **Windows, PowerShell 5.1 y VS Code**. Repo en
  `C:\Users\mcmol\Documents\GitHub\buscador-practicas`. `uv` instalado con winget.
- Actúa como ingeniero senior: código limpio y modular, MVP sin complejidad innecesaria,
  y **no des nada por hecho sin haberlo comprobado** (tests + ejecución real).

## Qué es este repositorio

Dos piezas que conviven:

1. **El buscador original** (en producción, NO romperlo): `buscar_ofertas.py` + `src/buscador/`.
   Consulta los portales Workday de las empresas de `config.yaml`, filtra prácticas por título
   y abre issues en GitHub con las nuevas. `ofertas_vistas.csv` es su registro.
   Mi PC lo ejecuta 2 veces al día (`ejecutar_local.ps1` + Programador de tareas), que hace
   `git pull --rebase --autostash` y sube commits "Ofertas actualizadas AAAA-MM-DD (PC local)"
   a `main`. Usa el `.venv` de la raíz y `requirements.txt`.
2. **La nueva app** (en desarrollo): `backend/` (FastAPI). Más adelante `frontend/` (React).
   Reutiliza `src/buscador` como dependencia local editable. Detalles en `backend/README.md`.

## Reglas importantes

- **No modifiques** `ofertas_vistas.csv` ni cambies el comportamiento de `buscar_ofertas.py`,
  `ejecutar_local.ps1` o `.github/workflows/buscar.yml` sin pedírmelo explícitamente.
  Si cambias algo de `src/buscador/`, sus 84 tests deben seguir pasando.
- **Workday bloquea servidores en la nube** (GitHub Actions responde 429). La recopilación real
  solo funciona desde mi PC. Los tests nunca acceden a la red: usan las 91 respuestas grabadas
  en `tests/fixtures/workday_grabacion.json` (`backend/tests/grabaciones.py`).
- Respetar condiciones de uso de las webs: nada de eludir CAPTCHAs, logins ni medidas antibot;
  pausas entre peticiones; preferir APIs oficiales o públicas. Nada de scraping de LinkedIn/Indeed.
- Datos personales (perfil, CV) solo en local (`backend/data/`, ignorado por Git).
  Nunca enviar el CV a una API externa sin mi permiso explícito. Secretos en `backend/.env`.

## Comandos

```powershell
# Buscador original (raíz)
.\.venv\Scripts\python.exe -m pytest                    # 84 tests
.\.venv\Scripts\python.exe buscar_ofertas.py --dry-run  # probar sin crear issues

# Nueva app (desde backend/)
uv sync                                                 # instalar dependencias
uv run alembic upgrade head                             # crear/actualizar la base de datos
uv run uvicorn app.main:app --reload --reload-dir app   # arrancar → http://127.0.0.1:8000/docs
uv run python -m app.recopilar [--empresa NOMBRE]       # buscar ofertas y guardarlas
uv run pytest                                           # tests del backend
uv run ruff check .                                     # estilo (línea máx. 100)
uv run alembic revision --autogenerate -m "descripción" # nueva migración (revisarla siempre)
```

En VS Code el intérprete debe ser `backend\.venv\Scripts\python.exe` para trabajar en el backend.

## Flujo de Git

- **Una rama y una pull request por paso**: `feature/<nombre>` (o `docs/`, `fix/`).
  Nunca commits directos a `main`. Commits en español, estilo Conventional Commits
  (`feat(backend): ...`, `fix: ...`, `docs: ...`).
- Antes de abrir la PR: `uv run pytest`, `uv run ruff check .`, `uv lock --check`
  y los tests de la raíz. Comprobar que el CI (workflows `Backend` y `Tests`) pasa.
- **Yo hago el merge**, no tú. Después hago `git pull` en mi PC.
- Ramas nuevas siempre desde el `main` actualizado (mi PC sube commits a diario).

## Arquitectura del backend

```
backend/app/
  main.py          create_app(settings): engine y session_factory en app.state
  core/            config.py (variables BP_*, pydantic-settings), logging.py
  api/deps.py      SettingsDep, DbDep (sesión por petición), UsuarioDep (404 si no hay perfil)
  api/routes/      health, perfil, preferencias, ofertas (+ ejecuciones)
  schemas/         Pydantic: entradas con extra="forbid" y "" → None
  services/        lógica de negocio; los endpoints solo traducen HTTP
  models/          SQLAlchemy 2: usuario.py, oferta.py, enums.py
  db/              Base (naming convention), FechaHoraUTC, crear_engine (PRAGMA foreign_keys)
  sources/         OfertaRecopilada (formato común), Fuente, FuenteWorkdayApp
  pipeline/        huella.py (detección de duplicados entre fuentes)
  recopilar.py     comando de recopilación (lee ../config.yaml)
alembic/versions/  migraciones (en Git)
```

Convenciones y decisiones ya tomadas:

- **Usuario único** (MVP local), pero todo cuelga de `usuario_id` para poder ser multiusuario.
- SQLite ahora; PostgreSQL cambiando `BP_DATABASE_URL`. Enums como texto + CHECK.
- Fechas siempre con zona horaria UTC (`FechaHoraUTC`; `ahora_utc()`), nunca `datetime.now()`.
- Migraciones: revisa lo autogenerado; columnas obligatorias en tablas con datos se añaden
  en 3 pasos (nullable → rellenar → NOT NULL). Las migraciones no importan código de la app.
  `tests/test_migraciones.py` falla si un modelo cambia sin migración.
- Habilidades: `nombre` (como se escribió) + `clave` normalizada única (`utils/texto.normalizar`).
- Recopilar solo filtra por **título** de prácticas (`config.yaml`); las preferencias personales
  (ubicaciones, palabras excluidas, modalidades, duración) se aplican **al consultar**
  (`ofertas_service.cumple_preferencias`). Lo desconocido no descarta. Las `palabras_clave`
  no filtran: servirán para ordenar por relevancia en la fase 4.
- Ingesta: upsert por (`fuente`, `id_externo`), no pisa datos de la ficha con vacíos, una fecha
  exacta nunca se sustituye por una estimada, todo o nada por empresa, cada empresa anotada en
  `ejecuciones_busqueda`.
- Modalidad: solo del campo del portal o de la ubicación, **nunca del título**
  ("Intern Remote Monitoring Support" no es teletrabajo).
- Tests: cada funcionalidad con sus tests; base de datos temporal por test (`tests/conftest.py`).

## Estado y plan

Hecho (PR #15–#19 y 2.8): esqueleto FastAPI, base de datos y migraciones, perfil/habilidades/
preferencias, recopilación de Workday (primera ejecución real: 589 prácticas de 16 empresas),
consulta y filtrado de ofertas, y **seguimiento** por oferta (estado + notas,
`PATCH /api/ofertas/{id}/seguimiento`; sin fila en `usuario_ofertas` = «nueva»; las
descartadas se ocultan por defecto). Mi perfil, 38 habilidades y preferencias ya están cargados.
En la API se llama «seguimiento» para no confundirlo con `Oferta.estado` (activa/expirada).

Siguiente, en este orden:

1. **2.5 Adzuna** (API oficial, clave gratuita) como segunda fuente.
2. **2.6 Duplicados entre fuentes** (huella + similitud con rapidfuzz).
3. **Fase 3 Automatización**: recopilación periódica, detección de ofertas expiradas (no vistas
   en N ejecuciones), notificaciones de nuevas ofertas compatibles.
4. **Fase 4 IA**: extraer habilidades de las descripciones, embeddings multilingües locales,
   porcentaje de compatibilidad con desglose, ayuda para adaptar el CV (LLM opcional).
5. **Fase 5 Frontend** (React + Vite + TypeScript + Tailwind), **Fase 6** integración,
   **Fase 7** README final, Docker y buenas prácticas de GitHub.

Pendiente menor: importar las preferencias desde `config.yaml`.
