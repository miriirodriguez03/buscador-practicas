"""Tests del seguimiento de ofertas: estados (guardada, aplicada…), notas, filtros y recuento."""
import pytest
from sqlalchemy import func, select

from app.models import EstadoOferta, Oferta, UsuarioOferta
from app.services.ingesta import ejecutar_fuente
from tests.test_ingesta import FuenteFalsa, oferta


@pytest.fixture
def ids(app, client):
    """Tres ofertas (dos activas y una expirada) y un perfil creado. Devuelve sus ids."""
    with app.state.session_factory() as db:
        ofertas = [
            Oferta(fuente="workday", id_externo=nombre, huella=nombre, empresa="Philips",
                   titulo=f"Intern {nombre}", url=f"https://ejemplo.com/{nombre}", estado=estado)
            for nombre, estado in [
                ("a", EstadoOferta.ACTIVA),
                ("b", EstadoOferta.ACTIVA),
                ("c", EstadoOferta.EXPIRADA),
            ]
        ]
        db.add_all(ofertas)
        db.commit()
        resultado = {o.id_externo: o.id for o in ofertas}
    client.put("/api/perfil", json={"nombre": "Miriam"})
    return resultado


def marcar(client, oferta_id, **datos):
    return client.patch(f"/api/ofertas/{oferta_id}/seguimiento", json=datos)


def listado(client, consulta=""):
    respuesta = client.get(f"/api/ofertas?estado=todas{consulta}")
    assert respuesta.status_code == 200, respuesta.text
    return {o["titulo"].split()[-1]: o["seguimiento"] for o in respuesta.json()["ofertas"]}


def filas_seguimiento(app):
    with app.state.session_factory() as db:
        return db.scalar(select(func.count()).select_from(UsuarioOferta))


# ── Marcar ofertas ────────────────────────────────────────────────────────


def test_sin_tocar_una_oferta_es_nueva_y_no_crea_filas(app, client, ids):
    seguimientos = listado(client)
    assert seguimientos["a"] == {"estado": "nueva", "notas": None, "actualizado": None}
    assert filas_seguimiento(app) == 0


def test_marcar_estado_y_notas(client, ids):
    respuesta = marcar(client, ids["a"], estado="guardada", notas="  Encaja con mi TFM  ")
    assert respuesta.status_code == 200, respuesta.text
    cuerpo = respuesta.json()
    assert (cuerpo["estado"], cuerpo["notas"]) == ("guardada", "Encaja con mi TFM")
    assert cuerpo["actualizado"] is not None

    assert listado(client)["a"]["estado"] == "guardada"
    detalle = client.get(f"/api/ofertas/{ids['a']}").json()
    assert detalle["seguimiento"]["notas"] == "Encaja con mi TFM"


def test_solo_cambia_lo_que_se_envia(app, client, ids):
    marcar(client, ids["a"], estado="pendiente", notas="Pedir carta")
    assert marcar(client, ids["a"], estado="aplicada").json()["notas"] == "Pedir carta"
    assert marcar(client, ids["a"], notas="Enviada el lunes").json()["estado"] == "aplicada"
    assert filas_seguimiento(app) == 1  # se actualiza la misma fila, no se duplica


def test_notas_vacias_borran_la_nota(client, ids):
    marcar(client, ids["a"], estado="guardada", notas="algo")
    assert marcar(client, ids["a"], notas="").json()["notas"] is None
    assert marcar(client, ids["a"], notas=None).json()["notas"] is None


def test_se_puede_volver_a_nueva(client, ids):
    marcar(client, ids["a"], estado="descartada")
    assert marcar(client, ids["a"], estado="nueva").json()["estado"] == "nueva"
    assert "a" in listado(client)


@pytest.mark.parametrize(
    "cuerpo",
    [
        {},  # nada que cambiar
        {"estado": "favorita"},  # estado que no existe
        {"estado": None},
        {"estado": ""},
        {"notas": "x" * 5001},
        {"estado": "guardada", "prioridad": 1},  # campo desconocido (errata)
    ],
)
def test_datos_invalidos_dan_422(app, client, ids, cuerpo):
    assert client.patch(f"/api/ofertas/{ids['a']}/seguimiento", json=cuerpo).status_code == 422
    assert filas_seguimiento(app) == 0


def test_oferta_inexistente_da_404(client, ids):
    assert marcar(client, 9999, estado="guardada").status_code == 404


def test_sin_perfil_da_404(client, ids):
    client.delete("/api/perfil")
    respuesta = marcar(client, ids["a"], estado="guardada")
    assert respuesta.status_code == 404
    assert "perfil" in respuesta.json()["detail"]


# ── Consultar ─────────────────────────────────────────────────────────────


def test_las_descartadas_se_ocultan_por_defecto(client, ids):
    marcar(client, ids["a"], estado="descartada")
    assert set(listado(client)) == {"b", "c"}
    assert set(listado(client, "&seguimiento=descartada")) == {"a"}


def test_filtrar_por_varios_estados(client, ids):
    marcar(client, ids["a"], estado="guardada")
    marcar(client, ids["b"], estado="aplicada")
    marcar(client, ids["c"], estado="pendiente")
    assert set(listado(client, "&seguimiento=guardada&seguimiento=aplicada")) == {"a", "b"}
    assert set(listado(client, "&seguimiento=nueva")) == set()
    assert client.get("/api/ofertas?seguimiento=favorita").status_code == 422


def test_sin_perfil_todas_son_nuevas(client, ids):
    client.delete("/api/perfil")
    assert {s["estado"] for s in listado(client).values()} == {"nueva"}
    assert set(listado(client, "&seguimiento=nueva")) == {"a", "b", "c"}


def test_resumen_por_seguimiento_cuenta_solo_activas(client, ids):
    marcar(client, ids["a"], estado="aplicada")
    marcar(client, ids["c"], estado="aplicada")  # expirada: no cuenta
    assert client.get("/api/ofertas/resumen").json()["por_seguimiento"] == {
        "nueva": 1, "guardada": 0, "pendiente": 0, "aplicada": 1, "descartada": 0,
    }


# ── Relación con el resto de la app ───────────────────────────────────────


def test_borrar_el_perfil_borra_los_seguimientos(app, client, ids):
    marcar(client, ids["a"], estado="aplicada", notas="privado")
    assert client.delete("/api/perfil").status_code == 204
    assert filas_seguimiento(app) == 0
    client.put("/api/perfil", json={"nombre": "Miriam"})
    assert listado(client)["a"]["estado"] == "nueva"


def test_volver_a_recopilar_no_pisa_el_seguimiento(app, client):
    with app.state.session_factory() as db:
        ejecutar_fuente(db, FuenteFalsa([oferta("x")]))
        oferta_id = db.scalar(select(Oferta.id))
    client.put("/api/perfil", json={"nombre": "Miriam"})
    marcar(client, oferta_id, estado="aplicada", notas="Entrevista el día 10")

    with app.state.session_factory() as db:
        ejecutar_fuente(db, FuenteFalsa([oferta("x", titulo="R&D Intern (updated)")]))

    detalle = client.get(f"/api/ofertas/{oferta_id}").json()
    assert detalle["titulo"] == "R&D Intern (updated)"
    assert detalle["seguimiento"]["estado"] == "aplicada"
    assert detalle["seguimiento"]["notas"] == "Entrevista el día 10"
