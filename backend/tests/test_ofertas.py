"""Tests de la consulta de ofertas: filtros, preferencias, orden, páginas y detalle."""
from datetime import date, timedelta

import pytest

from app.db.base import ahora_utc
from app.models import (
    EjecucionBusqueda,
    EstadoEjecucion,
    EstadoOferta,
    Modalidad,
    Oferta,
)

OFERTAS = [
    # id_externo, empresa, título, ubicación, país, modalidad, publicada (días atrás), extra
    ("1", "Philips", "R&D Intern Biomechanics", "Madrid", "Spain", Modalidad.HIBRIDA, 1, {}),
    ("2", "Medtronic", "Clinical Intern", "Barcelona, Spain", "Spain", Modalidad.DESCONOCIDA,
     5, {}),
    ("3", "Roche", "Werkstudent Data Science", "Basel", "Switzerland", Modalidad.PRESENCIAL, 3, {}),
    ("4", "Medtronic", "Field Sales Trainee", "Kulim, Kedah", "Malaysia", Modalidad.DESCONOCIDA,
     2, {}),
    ("5", "Abbott", "Senior Intern Program Manager", "Madrid", "Spain", Modalidad.DESCONOCIDA, 4,
     {}),
    ("6", "GE HealthCare", "Imaging Intern", "Remote, Spain", "Spain", Modalidad.REMOTA, None,
     {"duracion_meses": 12}),
    ("7", "Almirall", "Becario Prácticas Farmacia", "Sant Feliu", "Spain", Modalidad.DESCONOCIDA,
     10, {"descripcion": "Análisis de datos con Python", "duracion_meses": 6}),
    ("8", "Philips", "Old Intern", "Eindhoven", "Netherlands", Modalidad.DESCONOCIDA, 40,
     {"estado": EstadoOferta.EXPIRADA}),
]

PREFERENCIAS = {
    "ubicaciones": ["Spain", "Switzerland"],
    "palabras_excluidas": ["senior", "manager"],
    "modalidades": ["hibrida", "remota"],
    "duracion_max_meses": 9,
}


@pytest.fixture
def con_ofertas(app, client):
    hoy = date(2026, 11, 29)
    with app.state.session_factory() as db:
        for id_ext, empresa, titulo, ubicacion, pais, modalidad, dias, extra in OFERTAS:
            db.add(Oferta(
                fuente="workday", id_externo=id_ext, huella=id_ext, empresa=empresa,
                titulo=titulo, ubicacion=ubicacion, pais=pais, modalidad=modalidad,
                url=f"https://ejemplo.com/{id_ext}",
                fecha_publicacion=hoy - timedelta(days=dias) if dias is not None else None,
                **extra,
            ))
        db.commit()
    return client


@pytest.fixture
def con_preferencias(con_ofertas):
    con_ofertas.put("/api/perfil", json={"nombre": "Miriam"})
    con_ofertas.put("/api/preferencias", json=PREFERENCIAS)
    return con_ofertas


def ids(respuesta):
    assert respuesta.status_code == 200, respuesta.text
    return [o["url"].rsplit("/", 1)[1] for o in respuesta.json()["ofertas"]]


# ── Sin preferencias ──────────────────────────────────────────────────────


def test_por_defecto_activas_y_mas_recientes_primero(con_ofertas):
    respuesta = con_ofertas.get("/api/ofertas")
    assert ids(respuesta) == ["1", "4", "3", "5", "2", "7", "6"]  # la 6 sin fecha, al final
    assert respuesta.json()["total"] == 7
    assert respuesta.json()["preferencias_aplicadas"] is False  # aún no hay perfil


def test_campos_de_cada_oferta(con_ofertas):
    oferta = con_ofertas.get("/api/ofertas").json()["ofertas"][0]
    assert oferta["empresa"] == "Philips"
    assert oferta["modalidad"] == "hibrida"
    assert oferta["fecha_publicacion"] == "2026-11-28"
    assert "descripcion" not in oferta  # solo en el detalle


@pytest.mark.parametrize(
    ("parametros", "esperados"),
    [
        ("estado=expiradas", ["8"]),
        # por empresa y, dentro de cada una, por título
        ("estado=todas&orden=empresa", ["5", "7", "6", "2", "4", "8", "1", "3"]),
        ("empresa=medtronic", ["4", "2"]),
        ("empresa=Philips&empresa=Roche", ["1", "3"]),
        ("pais=Spain", ["1", "5", "2", "7", "6"]),
        ("pais=switzerland&pais=Malaysia", ["4", "3"]),
        ("modalidad=hibrida&modalidad=remota", ["1", "6"]),
        ("publicada_desde=2026-11-26", ["1", "4", "3"]),
        ("q=intern", ["1", "5", "2", "6"]),
        ("q=PRACTICAS", ["7"]),  # sin tildes ni mayúsculas
        ("q=python", ["7"]),  # también en la descripción
        ("q=medtronic", ["4", "2"]),  # y en la empresa
    ],
)
def test_filtros(con_ofertas, parametros, esperados):
    assert ids(con_ofertas.get(f"/api/ofertas?{parametros}")) == esperados


def test_paginas(con_ofertas):
    primera = con_ofertas.get("/api/ofertas?por_pagina=3").json()
    assert (primera["total"], primera["paginas"], len(primera["ofertas"])) == (7, 3, 3)
    tercera = con_ofertas.get("/api/ofertas?por_pagina=3&pagina=3")
    assert ids(tercera) == ["6"]
    assert ids(con_ofertas.get("/api/ofertas?por_pagina=3&pagina=9")) == []


@pytest.mark.parametrize(
    "parametros",
    ["por_pagina=0", "por_pagina=101", "pagina=0", "modalidad=teletrabajo",
     "estado=borradas", "publicada_desde=ayer", "parametro_inventado=1"],
)
def test_parametros_invalidos_dan_422(con_ofertas, parametros):
    assert con_ofertas.get(f"/api/ofertas?{parametros}").status_code == 422


# ── Con preferencias ──────────────────────────────────────────────────────


def test_aplica_las_preferencias_guardadas(con_preferencias):
    respuesta = con_preferencias.get("/api/ofertas")
    # 1: España, híbrida ✓ · 2: España, modalidad desconocida → se mantiene
    # 3: Suiza pero presencial ✗ · 4: Malasia ✗ · 5: «Senior … Manager» ✗
    # 6: remota pero 12 meses > 9 ✗ · 7: España, 6 meses ✓
    assert ids(respuesta) == ["1", "2", "7"]
    assert respuesta.json()["preferencias_aplicadas"] is True


def test_se_pueden_desactivar_las_preferencias(con_preferencias):
    respuesta = con_preferencias.get("/api/ofertas?usar_preferencias=false")
    assert respuesta.json()["total"] == 7
    assert respuesta.json()["preferencias_aplicadas"] is False


def test_preferencias_y_filtros_se_combinan(con_preferencias):
    assert ids(con_preferencias.get("/api/ofertas?q=intern")) == ["1", "2"]


def test_ubicaciones_por_palabra_completa_y_sin_tildes(con_preferencias):
    con_preferencias.put("/api/preferencias", json={"ubicaciones": ["madrid", "Barcelóna"]})
    assert ids(con_preferencias.get("/api/ofertas")) == ["1", "5", "2"]


def test_oferta_sin_ubicacion_no_se_descarta(app, con_preferencias):
    with app.state.session_factory() as db:
        db.add(Oferta(fuente="workday", id_externo="9", huella="9", empresa="Stryker",
                      titulo="Intern", url="https://ejemplo.com/9"))
        db.commit()
    assert "9" in ids(con_preferencias.get("/api/ofertas"))


def test_preferencias_vacias_no_filtran_nada(con_ofertas):
    con_ofertas.put("/api/perfil", json={"nombre": "Miriam"})
    respuesta = con_ofertas.get("/api/ofertas")
    assert respuesta.json()["total"] == 7
    assert respuesta.json()["preferencias_aplicadas"] is False  # sin preferencias guardadas


# ── Detalle, resumen y ejecuciones ────────────────────────────────────────


def test_detalle_de_una_oferta(con_ofertas):
    primera = con_ofertas.get("/api/ofertas?q=python").json()["ofertas"][0]
    detalle = con_ofertas.get(f"/api/ofertas/{primera['id']}")
    assert detalle.status_code == 200
    assert detalle.json()["descripcion"] == "Análisis de datos con Python"
    assert detalle.json()["fuente"] == "workday"
    assert detalle.json()["duracion_meses"] == 6


def test_detalle_inexistente_da_404(con_ofertas):
    assert con_ofertas.get("/api/ofertas/9999").status_code == 404
    assert con_ofertas.get("/api/ofertas/abc").status_code == 422


def test_resumen(con_ofertas):
    resumen = con_ofertas.get("/api/ofertas/resumen").json()
    assert (resumen["activas"], resumen["expiradas"]) == (7, 1)
    assert resumen["por_empresa"][0] == {"nombre": "Medtronic", "ofertas": 2}
    assert {"nombre": "Philips", "ofertas": 1} in resumen["por_empresa"]  # la expirada no cuenta
    assert resumen["por_pais"][0] == {"nombre": "Spain", "ofertas": 5}


def test_resumen_sin_ofertas(client):
    assert client.get("/api/ofertas/resumen").json() == {
        "activas": 0, "expiradas": 0, "por_empresa": [], "por_pais": [],
        "por_seguimiento": {
            "nueva": 0, "guardada": 0, "pendiente": 0, "aplicada": 0, "descartada": 0,
        },
    }


def test_ultimas_ejecuciones(app, client):
    with app.state.session_factory() as db:
        db.add_all([
            EjecucionBusqueda(fuente="workday:Philips", estado=EstadoEjecucion.COMPLETADA,
                              ofertas_encontradas=10, ofertas_nuevas=2, fin=ahora_utc()),
            EjecucionBusqueda(fuente="workday:Lilly", estado=EstadoEjecucion.FALLIDA,
                              error="HTTPError: 500", fin=ahora_utc()),
        ])
        db.commit()
    ejecuciones = client.get("/api/ejecuciones").json()
    assert [e["fuente"] for e in ejecuciones] == ["workday:Lilly", "workday:Philips"]
    assert ejecuciones[0]["estado"] == "fallida"
    assert ejecuciones[0]["error"] == "HTTPError: 500"
    assert len(client.get("/api/ejecuciones?limite=1").json()) == 1
    assert client.get("/api/ejecuciones?limite=0").status_code == 422
