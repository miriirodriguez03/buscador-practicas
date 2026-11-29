"""Test de extremo a extremo del comando `python -m app.recopilar` con Workday grabado."""
from datetime import date

import pytest
from sqlalchemy import func, select

from app.core.config import get_settings
from app.db.session import crear_engine, crear_session_factory
from app.models import Base, EjecucionBusqueda, EstadoEjecucion, Oferta
from app.recopilar import main
from tests.grabaciones import CONFIG_REDUCIDA, FECHA_GRABACION, Reproductor

HOY = date.fromisoformat(FECHA_GRABACION)


@pytest.fixture
def base_de_datos(database_url, monkeypatch):
    """El comando lee BP_DATABASE_URL, como en el uso real."""
    monkeypatch.setenv("BP_DATABASE_URL", database_url)
    get_settings.cache_clear()
    engine = crear_engine(database_url)
    yield engine
    engine.dispose()
    get_settings.cache_clear()


@pytest.fixture
def preparada(base_de_datos):
    Base.metadata.create_all(base_de_datos)
    return base_de_datos


def ejecutar(*argumentos, reproductor=None):
    lineas: list[str] = []
    codigo = main(
        ["--config", str(CONFIG_REDUCIDA), *argumentos],
        enviar=reproductor or Reproductor(),
        dormir=lambda _: None,
        hoy=HOY,
        log=lineas.append,
    )
    return codigo, "\n".join(lineas)


def contar(engine, consulta):
    with crear_session_factory(engine)() as db:
        return db.scalar(consulta)


def test_guarda_las_practicas_de_todas_las_empresas(preparada):
    codigo, salida = ejecutar()

    assert codigo == 0
    assert "✅ Medtronic:" in salida
    assert "✅ CompuGroup Medical:" in salida
    assert "✅ Almirall:" in salida
    assert "Total: 58 prácticas encontradas, 58 nuevas" in salida
    assert contar(preparada, select(func.count()).select_from(Oferta)) == 58
    assert contar(
        preparada,
        select(func.count()).where(EjecucionBusqueda.estado == EstadoEjecucion.COMPLETADA),
    ) == 3


def test_la_segunda_vez_no_hay_nuevas(preparada):
    ejecutar()
    codigo, salida = ejecutar()
    assert codigo == 0
    assert "Total: 58 prácticas encontradas, 0 nuevas" in salida
    assert contar(preparada, select(func.count()).select_from(Oferta)) == 58


def test_solo_una_empresa(preparada):
    codigo, salida = ejecutar("--empresa", "almirall")
    assert codigo == 0
    assert "Almirall" in salida and "Medtronic" not in salida


def test_empresa_inexistente(preparada):
    codigo, salida = ejecutar("--empresa", "Inventada")
    assert codigo == 2
    assert "Ninguna empresa" in salida


def test_si_todas_fallan_termina_con_error(preparada):
    def bloqueado(*_args, **_kwargs):
        from tests.grabaciones import RespuestaFalsa

        return RespuestaFalsa(403)

    codigo, salida = ejecutar(reproductor=bloqueado)
    assert codigo == 1
    assert "Empresas con error: 3 de 3" in salida
    assert contar(preparada, select(func.count()).select_from(Oferta)) == 0


def test_avisa_si_falta_preparar_la_base_de_datos(base_de_datos):
    codigo, salida = ejecutar()
    assert codigo == 2
    assert "uv run alembic upgrade head" in salida


def test_config_incorrecta(preparada, tmp_path):
    rota = tmp_path / "config.yaml"
    rota.write_text("empresas: [esto: no, es: valido\n", encoding="utf-8")
    codigo, salida = ejecutar("--config", str(rota))
    assert codigo == 2
    assert "config.yaml" in salida
