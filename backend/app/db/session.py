"""Creación del motor de base de datos y de las sesiones."""
from pathlib import Path

from sqlalchemy import Engine, create_engine, event
from sqlalchemy.engine import make_url
from sqlalchemy.orm import Session, sessionmaker


def crear_engine(database_url: str, **kwargs) -> Engine:
    """Crea el motor. Con SQLite, crea la carpeta del archivo y activa las claves foráneas."""
    url = make_url(database_url)
    es_sqlite = url.get_backend_name() == "sqlite"

    if es_sqlite:
        # FastAPI atiende peticiones en varios hilos; SQLite lo permite con esta opción.
        kwargs.setdefault("connect_args", {"check_same_thread": False})
        if url.database and url.database != ":memory:":
            Path(url.database).parent.mkdir(parents=True, exist_ok=True)

    engine = create_engine(url, **kwargs)

    if es_sqlite:
        # SQLite no comprueba las claves foráneas salvo que se le pida en cada conexión.
        @event.listens_for(engine, "connect")
        def _activar_claves_foraneas(conexion_dbapi, _registro):
            cursor = conexion_dbapi.cursor()
            cursor.execute("PRAGMA foreign_keys=ON")
            cursor.close()

    return engine


def crear_session_factory(engine: Engine) -> sessionmaker[Session]:
    return sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)
