"""Piezas comunes de los tests: configuración, base de datos temporal y cliente HTTP."""
import pytest
from fastapi.testclient import TestClient

from app.core.config import Settings
from app.db.session import crear_engine, crear_session_factory
from app.main import create_app
from app.models import Base


@pytest.fixture
def database_url(tmp_path):
    """Cada test usa su propio archivo SQLite, que se borra al terminar."""
    return f"sqlite:///{tmp_path / 'test.db'}"


@pytest.fixture
def settings(database_url):
    return Settings(
        _env_file=None,
        environment="test",
        database_url=database_url,
        cors_origins=["http://localhost:5173"],
    )


@pytest.fixture
def engine(database_url):
    engine = crear_engine(database_url)
    Base.metadata.create_all(engine)
    yield engine
    engine.dispose()


@pytest.fixture
def db(engine):
    with crear_session_factory(engine)() as session:
        yield session


@pytest.fixture
def app(settings):
    app = create_app(settings)
    Base.metadata.create_all(app.state.engine)  # en los tests no hace falta Alembic
    return app


@pytest.fixture
def client(app):
    with TestClient(app) as c:
        yield c
