"""Tests del esqueleto de la API: endpoint de estado, configuración y CORS."""
import pytest
from sqlalchemy.exc import OperationalError

from app import __version__
from app.api.deps import get_db
from app.core.config import Settings


def test_health_responde_ok(client):
    respuesta = client.get("/api/health")
    assert respuesta.status_code == 200
    assert respuesta.json() == {
        "status": "ok",
        "version": __version__,
        "environment": "test",
        "database": "ok",
    }


def test_health_avisa_si_la_base_de_datos_falla(app, client):
    class SesionRota:
        def execute(self, *_args, **_kwargs):
            raise OperationalError("SELECT 1", {}, Exception("sin conexión"))

    app.dependency_overrides[get_db] = lambda: SesionRota()
    respuesta = client.get("/api/health")
    assert respuesta.status_code == 503
    assert respuesta.json()["status"] == "error"
    assert respuesta.json()["database"] == "error"


def test_ruta_inexistente_da_404(client):
    assert client.get("/api/no-existe").status_code == 404


def test_cors_permite_el_frontend(client):
    respuesta = client.get("/api/health", headers={"Origin": "http://localhost:5173"})
    assert respuesta.headers["access-control-allow-origin"] == "http://localhost:5173"


def test_cors_rechaza_otros_origenes(client):
    respuesta = client.get("/api/health", headers={"Origin": "https://otra-web.com"})
    assert "access-control-allow-origin" not in respuesta.headers


def test_config_se_lee_de_variables_de_entorno(monkeypatch):
    monkeypatch.setenv("BP_ENVIRONMENT", "production")
    monkeypatch.setenv("BP_CORS_ORIGINS", '["https://mi-app.com"]')
    settings = Settings(_env_file=None)
    assert settings.environment == "production"
    assert settings.cors_origins == ["https://mi-app.com"]


def test_config_rechaza_valores_invalidos(monkeypatch):
    monkeypatch.setenv("BP_ENVIRONMENT", "inventado")
    with pytest.raises(ValueError):
        Settings(_env_file=None)
