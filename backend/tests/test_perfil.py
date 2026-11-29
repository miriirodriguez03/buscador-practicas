"""Tests de los endpoints de perfil, habilidades y preferencias."""
import pytest
from sqlalchemy import func, select

from app.models import Habilidad, Oferta

PERFIL = {
    "nombre": "Miriam",
    "email": "miriam@example.com",
    "titulacion": "Máster en Ingeniería Biomecánica y Dispositivos Médicos",
    "universidad": "Universidad Politécnica de Madrid",
    "anio_fin_estudios": 2027,
    "experiencia": "Prácticas en laboratorio de biomecánica (6 meses).",
    "idiomas": [{"idioma": "Inglés", "nivel": "C1"}, {"idioma": "Español", "nivel": "nativo"}],
    "cv_texto": "Ingeniera biomédica con experiencia en análisis de marcha...",
}


@pytest.fixture
def con_perfil(client):
    assert client.put("/api/perfil", json=PERFIL).status_code == 201
    return client


def contar(app, modelo):
    with app.state.session_factory() as db:
        return db.scalar(select(func.count()).select_from(modelo))


# ── Perfil ────────────────────────────────────────────────────────────────


def test_sin_perfil_da_404_con_mensaje_claro(client):
    respuesta = client.get("/api/perfil")
    assert respuesta.status_code == 404
    assert "PUT /api/perfil" in respuesta.json()["detail"]


def test_crear_perfil_devuelve_201_y_los_datos(client):
    respuesta = client.put("/api/perfil", json=PERFIL)
    assert respuesta.status_code == 201
    datos = respuesta.json()
    assert datos["titulacion"] == PERFIL["titulacion"]
    assert datos["idiomas"] == PERFIL["idiomas"]
    assert datos["habilidades"] == []
    assert client.get("/api/perfil").json() == datos


def test_actualizar_perfil_devuelve_200_y_sustituye_los_datos(con_perfil):
    cambios = PERFIL | {"universidad": "Universidad de Zaragoza", "email": None}
    respuesta = con_perfil.put("/api/perfil", json=cambios)
    assert respuesta.status_code == 200
    assert respuesta.json()["universidad"] == "Universidad de Zaragoza"
    assert respuesta.json()["email"] is None


def test_solo_el_nombre_es_obligatorio(client):
    respuesta = client.put("/api/perfil", json={"nombre": "Miriam"})
    assert respuesta.status_code == 201
    assert respuesta.json()["titulacion"] is None


def test_textos_vacios_se_guardan_como_sin_dato(client):
    respuesta = client.put("/api/perfil", json={"nombre": "  Miriam ", "universidad": "   "})
    assert respuesta.json()["nombre"] == "Miriam"
    assert respuesta.json()["universidad"] is None


@pytest.mark.parametrize(
    ("campo", "valor"),
    [
        ("email", "no-es-un-email"),
        ("anio_fin_estudios", 1800),
        ("idiomas", [{"idioma": "Inglés", "nivel": "Avanzado"}]),
        ("nombre", ""),
        ("campo_inventado", "x"),
    ],
)
def test_datos_invalidos_dan_422(client, campo, valor):
    respuesta = client.put("/api/perfil", json=PERFIL | {campo: valor})
    assert respuesta.status_code == 422
    assert respuesta.json()["detail"][0]["loc"][1] == campo
    assert client.get("/api/perfil").status_code == 404  # no se ha guardado nada


# ── Habilidades ───────────────────────────────────────────────────────────


def test_habilidades_sin_perfil_dan_404(client):
    respuesta = client.put("/api/perfil/habilidades", json=[{"nombre": "Python"}])
    assert respuesta.status_code == 404


def test_guardar_habilidades(con_perfil):
    respuesta = con_perfil.put(
        "/api/perfil/habilidades",
        json=[
            {"nombre": "SolidWorks", "nivel": "avanzado", "categoria": "CAD"},
            {"nombre": "Python"},
        ],
    )
    assert respuesta.status_code == 200
    assert respuesta.json()["habilidades"] == [
        {"nombre": "Python", "nivel": "intermedio", "categoria": None},
        {"nombre": "SolidWorks", "nivel": "avanzado", "categoria": "CAD"},
    ]


def test_habilidades_escritas_distinto_cuentan_una_vez(app, con_perfil):
    respuesta = con_perfil.put(
        "/api/perfil/habilidades",
        json=[{"nombre": "Pythón", "nivel": "basico"}, {"nombre": " python ", "nivel": "avanzado"}],
    )
    assert respuesta.json()["habilidades"] == [
        {"nombre": "Pythón", "nivel": "avanzado", "categoria": None}
    ]
    assert contar(app, Habilidad) == 1


def test_sustituir_habilidades_quita_las_que_no_estan_y_cambia_niveles(app, con_perfil):
    con_perfil.put(
        "/api/perfil/habilidades",
        json=[{"nombre": "Python", "nivel": "basico"}, {"nombre": "MATLAB"}],
    )
    respuesta = con_perfil.put(
        "/api/perfil/habilidades",
        json=[{"nombre": "python", "nivel": "avanzado"}, {"nombre": "ISO 13485"}],
    )
    assert respuesta.json()["habilidades"] == [
        {"nombre": "ISO 13485", "nivel": "intermedio", "categoria": None},
        {"nombre": "Python", "nivel": "avanzado", "categoria": None},  # conserva la forma original
    ]
    # MATLAB sale del perfil pero sigue en el catálogo (lo usarán las ofertas)
    assert contar(app, Habilidad) == 3


def test_lista_vacia_quita_todas_las_habilidades(con_perfil):
    con_perfil.put("/api/perfil/habilidades", json=[{"nombre": "Python"}])
    respuesta = con_perfil.put("/api/perfil/habilidades", json=[])
    assert respuesta.json()["habilidades"] == []


def test_nivel_de_habilidad_invalido_da_422(con_perfil):
    respuesta = con_perfil.put(
        "/api/perfil/habilidades", json=[{"nombre": "Python", "nivel": "experto"}]
    )
    assert respuesta.status_code == 422


def test_actualizar_perfil_no_borra_las_habilidades(con_perfil):
    con_perfil.put("/api/perfil/habilidades", json=[{"nombre": "Python"}])
    respuesta = con_perfil.put("/api/perfil", json=PERFIL | {"nombre": "Miriam R."})
    assert [h["nombre"] for h in respuesta.json()["habilidades"]] == ["Python"]


# ── Preferencias ──────────────────────────────────────────────────────────


def test_preferencias_sin_perfil_dan_404(client):
    assert client.get("/api/preferencias").status_code == 404


def test_preferencias_por_defecto_vacias(con_perfil):
    respuesta = con_perfil.get("/api/preferencias")
    assert respuesta.status_code == 200
    assert respuesta.json() == {
        "palabras_clave": [],
        "palabras_excluidas": [],
        "sectores": [],
        "ubicaciones": [],
        "modalidades": [],
        "duracion_max_meses": None,
    }


def test_guardar_preferencias_limpia_las_listas(con_perfil):
    respuesta = con_perfil.put(
        "/api/preferencias",
        json={
            "palabras_clave": ["intern", "Intern ", "", "prácticas"],
            "palabras_excluidas": ["senior", "manager"],
            "sectores": ["Tecnología médica", "Farmacéutica"],
            "ubicaciones": ["Madrid", "madrid", "Barcelona"],
            "modalidades": ["hibrida", "remota", "hibrida"],
            "duracion_max_meses": 6,
        },
    )
    assert respuesta.status_code == 200
    datos = respuesta.json()
    assert datos["palabras_clave"] == ["intern", "prácticas"]
    assert datos["ubicaciones"] == ["Madrid", "Barcelona"]
    assert datos["modalidades"] == ["hibrida", "remota"]
    assert con_perfil.get("/api/preferencias").json() == datos


@pytest.mark.parametrize(
    "cambio",
    [
        {"modalidades": ["desconocida"]},
        {"modalidades": ["teletrabajo"]},
        {"duracion_max_meses": 0},
        {"palabras_clave": ["x" * 101]},
    ],
)
def test_preferencias_invalidas_dan_422(con_perfil, cambio):
    assert con_perfil.put("/api/preferencias", json=cambio).status_code == 422


# ── Borrado de datos ──────────────────────────────────────────────────────


def test_borrar_perfil_elimina_mis_datos_pero_no_las_ofertas(app, con_perfil):
    con_perfil.put("/api/perfil/habilidades", json=[{"nombre": "Python"}])
    con_perfil.put("/api/preferencias", json={"ubicaciones": ["Madrid"]})
    with app.state.session_factory() as db:
        db.add(Oferta(fuente="workday", id_externo="1", huella="h", empresa="Philips",
                      titulo="Intern", url="https://example.com/1"))
        db.commit()

    assert con_perfil.delete("/api/perfil").status_code == 204
    assert con_perfil.get("/api/perfil").status_code == 404
    assert con_perfil.get("/api/preferencias").status_code == 404
    assert contar(app, Oferta) == 1

    # Se puede volver a empezar desde cero
    assert con_perfil.put("/api/perfil", json={"nombre": "Miriam"}).status_code == 201
    assert con_perfil.get("/api/perfil").json()["habilidades"] == []
