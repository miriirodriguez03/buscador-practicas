"""Entorno de Alembic: conecta las migraciones con la configuración y los modelos de la app."""
from logging.config import fileConfig

from alembic import context

from app.core.config import get_settings
from app.db.session import crear_engine
from app.models import Base

config = context.config
# Los tests desactivan esto para que Alembic no reconfigure el logging de pytest.
if config.config_file_name is not None and config.attributes.get("configurar_logging", True):
    fileConfig(config.config_file_name)

target_metadata = Base.metadata


def _database_url() -> str:
    # Los tests pasan su propia URL con config.set_main_option("sqlalchemy.url", ...)
    return config.get_main_option("sqlalchemy.url") or get_settings().database_url


def _opciones_comunes() -> dict:
    return {
        "target_metadata": target_metadata,
        # SQLite no sabe modificar columnas: Alembic recrea la tabla («modo batch»).
        "render_as_batch": True,
        "compare_type": True,
    }


def run_migrations_offline() -> None:
    """Genera el SQL sin conectarse (uv run alembic upgrade head --sql)."""
    context.configure(url=_database_url(), literal_binds=True, **_opciones_comunes())
    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    engine = crear_engine(_database_url())
    with engine.connect() as connection:
        context.configure(connection=connection, **_opciones_comunes())
        with context.begin_transaction():
            context.run_migrations()
    engine.dispose()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
