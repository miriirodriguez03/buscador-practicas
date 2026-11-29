"""Respuestas reales de Workday grabadas (las mismas que usan los tests de src/buscador).

Permiten probar las fuentes sin conectarse a Internet.
"""
import json
from pathlib import Path

import requests

FIXTURES = Path(__file__).resolve().parents[2] / "tests" / "fixtures"
GRABACION = FIXTURES / "workday_grabacion.json"
CONFIG_REDUCIDA = FIXTURES / "config_reducida.yaml"  # Medtronic, CompuGroup Medical y Almirall
FECHA_GRABACION = "2026-11-20"


class RespuestaFalsa:
    def __init__(self, estado=200, datos=None, url="https://falso"):
        self.status_code = estado
        self._datos = datos if datos is not None else {}
        self.headers = {}
        self.url = url

    def json(self):
        return self._datos

    def raise_for_status(self):
        if self.status_code >= 400:
            raise requests.HTTPError(f"{self.status_code} para {self.url}", response=self)


class Reproductor:
    """Sustituye a requests.request: devuelve la respuesta grabada para cada petición.

    Una petición que no está grabada hace fallar el test (AssertionError), para que no
    pase desapercibido que el código pide algo distinto de lo esperado.
    """

    def __init__(self, ruta: Path = GRABACION, extra: dict | None = None):
        self.pendientes: dict = {}
        for r in json.loads(ruta.read_text(encoding="utf-8")):
            clave = self._clave(r["metodo"], r["url"], r["cuerpo"])
            self.pendientes.setdefault(clave, []).append(r)
        self.extra = extra or {}  # url -> RespuestaFalsa, para simular casos concretos
        self.llamadas = 0

    @staticmethod
    def _clave(metodo, url, cuerpo):
        return metodo, url, json.dumps(cuerpo, sort_keys=True)

    def __call__(self, metodo, url, json=None, **_):
        self.llamadas += 1
        if url in self.extra:
            return self.extra[url]
        cola = self.pendientes.get(self._clave(metodo, url, json))
        if not cola:
            raise AssertionError(f"petición no grabada: {metodo} {url} {json}")
        r = cola.pop(0)
        return RespuestaFalsa(r["estado"], r["json"], url=url)
