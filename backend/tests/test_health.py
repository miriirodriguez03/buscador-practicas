"""Tests del esqueleto de la API: endpoint de estado, configuración y CORS."""
import pytest
from fastapi.testclient import TestClient

from app import __version__
from app.core.config import Settings
from app.main import create_app


@pytest.fixture
def client():
    settings = Settings(environment="test", cors_origins=["http://localhost:5173"])
    with TestClient(create_app(settings)) as c:
        yield c


def test_health_responde_ok(client):
    respuesta = client.get("/api/health")
    assert respuesta.status_code == 200
    assert respuesta.json() == {"status": "ok", "version": __version__, "environment": "test"}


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
