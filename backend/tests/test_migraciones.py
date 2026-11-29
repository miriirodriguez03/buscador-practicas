"""Las migraciones de Alembic deben crear exactamente las tablas que definen los modelos."""
from pathlib import Path

import pytest
from alembic import command
from alembic.autogenerate import compare_metadata
from alembic.config import Config
from alembic.migration import MigrationContext
from sqlalchemy import inspect

from app.db.session import crear_engine
from app.models import Base

ALEMBIC_INI = Path(__file__).resolve().parents[1] / "alembic.ini"


@pytest.fixture
def alembic_config(database_url):
    config = Config(ALEMBIC_INI)
    config.set_main_option("sqlalchemy.url", database_url)
    config.attributes["configurar_logging"] = False
    return config


def test_upgrade_head_coincide_con_los_modelos(alembic_config, database_url):
    command.upgrade(alembic_config, "head")

    engine = crear_engine(database_url)
    with engine.connect() as conexion:
        contexto = MigrationContext.configure(conexion, opts={"compare_type": True})
        diferencias = compare_metadata(contexto, Base.metadata)
    engine.dispose()

    assert diferencias == [], (
        "Los modelos han cambiado sin migración. Crea una con:\n"
        "  uv run alembic revision --autogenerate -m 'descripción'"
    )


def test_downgrade_deja_la_base_de_datos_vacia(alembic_config, database_url):
    command.upgrade(alembic_config, "head")
    command.downgrade(alembic_config, "base")

    engine = crear_engine(database_url)
    tablas = set(inspect(engine).get_table_names())
    engine.dispose()
    assert tablas <= {"alembic_version"}
