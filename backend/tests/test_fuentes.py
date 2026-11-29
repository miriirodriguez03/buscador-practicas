"""Tests de la fuente Workday de la app, con respuestas reales grabadas."""
from datetime import date

import pytest
from buscador.config import Empresa, cargar_config
from buscador.http import ClienteHttp

from app.models import Modalidad
from app.sources import FuenteWorkdayApp, ParametrosBusqueda, crear_fuente
from app.sources.base import detectar_modalidad, html_a_texto
from tests.grabaciones import CONFIG_REDUCIDA, FECHA_GRABACION, Reproductor, RespuestaFalsa

HOY = date.fromisoformat(FECHA_GRABACION)
MEDTRONIC_WEB = "https://medtronic.wd1.myworkdayjobs.com/MedtronicCareers"
MEDTRONIC_API = "https://medtronic.wd1.myworkdayjobs.com/wday/cxs/medtronic/MedtronicCareers"
FICHA_KULIM = f"{MEDTRONIC_API}/job/Kulim-Kedah-Malaysia/Intern_R78860"


@pytest.fixture
def config():
    return cargar_config(CONFIG_REDUCIDA)


@pytest.fixture
def parametros(config):
    return ParametrosBusqueda(config.terminos, config.palabras_titulo, config.palabras_excluidas)


def fuente_de(nombre, config, parametros, reproductor):
    empresa = next(e for e in config.empresas if e.nombre == nombre)
    cliente = ClienteHttp(pausa=0, enviar=reproductor, dormir=lambda _: None, log=lambda _: None)
    return crear_fuente(empresa, cliente, parametros, HOY)


def test_recopila_solo_practicas_con_los_datos_de_la_ficha(config, parametros):
    reproductor = Reproductor()
    ofertas = list(fuente_de("Medtronic", config, parametros, reproductor).recopilar())

    assert ofertas, "debería encontrar prácticas en Medtronic"
    titulos = [o.titulo.lower() for o in ofertas]
    practicas = ("intern", "trainee", "graduate", "co-op", "apprentice", "werkstudent")
    assert all(any(p in t for p in practicas) for t in titulos)
    assert not any("senior" in t or "manager" in t for t in titulos)
    assert len({o.id_externo for o in ofertas}) == len(ofertas)  # sin repetidas

    kulim = next(o for o in ofertas if o.id_externo.endswith("/Intern_R78860"))
    assert kulim.fuente == "workday"
    assert kulim.empresa == "Medtronic"
    assert kulim.id_externo == "medtronic/MedtronicCareers/job/Kulim-Kedah-Malaysia/Intern_R78860"
    assert kulim.url == f"{MEDTRONIC_WEB}/job/Kulim-Kedah-Malaysia/Intern_R78860"
    assert kulim.pais == "Malaysia"
    assert kulim.ubicacion == "Kulim, Kedah, Malaysia"  # sin repetir el país
    assert kulim.fecha_publicacion == date(2026, 10, 8)
    assert kulim.fecha_exacta is True


def test_hace_las_mismas_peticiones_que_el_buscador_actual(config, parametros):
    """Mismo filtro de título que buscar_ofertas.py: abre exactamente las mismas fichas."""
    reproductor = Reproductor()
    total = 0
    for empresa in config.empresas:
        total += len(list(fuente_de(empresa.nombre, config, parametros, reproductor).recopilar()))
    assert reproductor.llamadas == 91  # 33 búsquedas + 58 fichas
    assert total == 58


def test_lee_descripcion_modalidad_y_enlace_de_inscripcion(config, parametros):
    ficha = {
        "jobPostingInfo": {
            "title": "R&D Intern - Biomechanics",
            "location": "Madrid",
            "country": {"descriptor": "Spain"},
            "startDate": "2026-11-17",
            "remoteType": "Hybrid",
            "externalUrl": "https://medtronic.wd1.myworkdayjobs.com/apply/123",
            "jobDescription": (
                "<p>Join our <b>R&amp;D</b> team.</p><ul><li>Python</li><li>MATLAB</li></ul>"
            ),
        }
    }
    reproductor = Reproductor(extra={FICHA_KULIM: RespuestaFalsa(200, ficha)})
    ofertas = fuente_de("Medtronic", config, parametros, reproductor).recopilar()
    oferta = next(o for o in ofertas if o.id_externo.endswith("/Intern_R78860"))

    assert oferta.titulo == "R&D Intern - Biomechanics"
    assert oferta.descripcion == "Join our\nR&D\nteam.\nPython\nMATLAB"
    assert oferta.modalidad is Modalidad.HIBRIDA
    assert oferta.url_inscripcion == "https://medtronic.wd1.myworkdayjobs.com/apply/123"
    assert oferta.ubicacion == "Madrid, Spain"


def test_si_la_ficha_falla_se_guarda_con_los_datos_del_listado(config, parametros):
    reproductor = Reproductor(extra={FICHA_KULIM: RespuestaFalsa(404)})
    ofertas = fuente_de("Medtronic", config, parametros, reproductor).recopilar()
    oferta = next(o for o in ofertas if o.id_externo.endswith("/Intern_R78860"))

    assert oferta.ubicacion == "Kulim, Kedah, Malaysia"  # la del listado
    assert oferta.pais is None
    assert oferta.fecha_exacta is False
    assert oferta.fecha_publicacion == date(2026, 10, 21)  # "Posted 30+ Days Ago" el 20/11


def test_si_el_portal_no_responde_la_fuente_falla(config, parametros):
    def sin_conexion(*_args, **_kwargs):
        return RespuestaFalsa(403)

    cliente = ClienteHttp(pausa=0, enviar=sin_conexion, dormir=lambda _: None, log=lambda _: None)
    fuente = crear_fuente(config.empresas[0], cliente, parametros, HOY)
    with pytest.raises(Exception, match="403"):
        list(fuente.recopilar())


def test_crear_fuente_elige_workday_o_rechaza(parametros):
    cliente = ClienteHttp(pausa=0)
    workday = Empresa("Philips", "https://philips.wd3.myworkdayjobs.com/jobs-and-careers")
    assert isinstance(crear_fuente(workday, cliente, parametros, HOY), FuenteWorkdayApp)
    with pytest.raises(ValueError):
        crear_fuente(Empresa("Otra", "https://otra.com/empleo"), cliente, parametros, HOY)


@pytest.mark.parametrize(
    ("textos", "esperada"),
    [
        (("Hybrid",), Modalidad.HIBRIDA),
        ((None, "Remote, Spain"), Modalidad.REMOTA),
        (("Madrid - Híbrido",), Modalidad.HIBRIDA),
        (("On-site",), Modalidad.PRESENCIAL),
        ((None, "Madrid, Spain"), Modalidad.DESCONOCIDA),
        ((None, ""), Modalidad.DESCONOCIDA),
    ],
)
def test_detectar_modalidad(textos, esperada):
    assert detectar_modalidad(*textos) is esperada


def test_un_titulo_con_remote_no_es_teletrabajo(config, parametros):
    ofertas = fuente_de("Medtronic", config, parametros, Reproductor()).recopilar()
    oferta = next(o for o in ofertas if o.titulo == "Intern Remote Monitoring Support")
    assert oferta.modalidad is Modalidad.DESCONOCIDA


def test_html_a_texto():
    assert html_a_texto(None) is None
    assert html_a_texto("  <p> </p> ") is None
    assert html_a_texto("<p>Uno   dos</p><br><p>tres</p>") == "Uno dos\ntres"
