"""Tests del guardado de ofertas en la base de datos."""
from collections.abc import Iterator
from datetime import date

from sqlalchemy import func, select

from app.models import EjecucionBusqueda, EstadoEjecucion, EstadoOferta, Modalidad, Oferta
from app.services.ingesta import ejecutar_fuente
from app.sources.base import Fuente, OfertaRecopilada


def oferta(id_externo="medtronic/x/job/1", **datos) -> OfertaRecopilada:
    valores = {
        "fuente": "workday",
        "id_externo": id_externo,
        "empresa": "Medtronic",
        "titulo": "R&D Intern",
        "url": f"https://medtronic.example/{id_externo}",
        "ubicacion": "Madrid, Spain",
        "pais": "Spain",
        "descripcion": "Biomechanics team",
        "fecha_publicacion": date(2026, 11, 17),
        "fecha_exacta": True,
    }
    return OfertaRecopilada(**(valores | datos))


class FuenteFalsa(Fuente):
    tipo = "workday"

    def __init__(self, ofertas, error=None, nombre="Medtronic"):
        super().__init__(nombre)
        self._ofertas, self._error = ofertas, error

    def recopilar(self) -> Iterator[OfertaRecopilada]:
        yield from self._ofertas
        if self._error:
            raise self._error


def ofertas_en(db):
    return db.scalars(select(Oferta).order_by(Oferta.id)).all()


def test_guarda_ofertas_nuevas_y_anota_la_ejecucion(db):
    ejecucion = ejecutar_fuente(db, FuenteFalsa([oferta("a"), oferta("b", titulo="Trainee")]))

    assert ejecucion.estado is EstadoEjecucion.COMPLETADA
    assert (ejecucion.ofertas_encontradas, ejecucion.ofertas_nuevas) == (2, 2)
    assert ejecucion.fuente == "workday:Medtronic"
    assert ejecucion.fin >= ejecucion.inicio
    guardadas = ofertas_en(db)
    assert [o.titulo for o in guardadas] == ["R&D Intern", "Trainee"]
    assert guardadas[0].estado is EstadoOferta.ACTIVA
    assert len(guardadas[0].huella) == 64
    assert guardadas[0].primera_vez == guardadas[0].ultima_vez


def test_volver_a_encontrarla_actualiza_sin_duplicar(db):
    ejecutar_fuente(db, FuenteFalsa([oferta()]))
    primera = ofertas_en(db)[0]
    vista_por_primera_vez = primera.primera_vez

    ejecucion = ejecutar_fuente(db, FuenteFalsa([oferta(titulo="R&D Intern (Biomechanics)")]))

    assert (ejecucion.ofertas_encontradas, ejecucion.ofertas_nuevas) == (1, 0)
    db.expire_all()
    [guardada] = ofertas_en(db)
    assert guardada.titulo == "R&D Intern (Biomechanics)"
    assert guardada.primera_vez == vista_por_primera_vez
    assert guardada.ultima_vez > vista_por_primera_vez


def test_no_pierde_datos_de_la_ficha_si_esta_vez_no_se_pudo_abrir(db):
    ejecutar_fuente(db, FuenteFalsa([oferta(modalidad=Modalidad.HIBRIDA)]))
    sin_ficha = oferta(
        ubicacion=None, pais=None, descripcion=None,
        fecha_publicacion=date(2026, 11, 15), fecha_exacta=False,  # estimada del listado
    )
    ejecutar_fuente(db, FuenteFalsa([sin_ficha]))

    db.expire_all()
    [guardada] = ofertas_en(db)
    assert guardada.pais == "Spain"
    assert guardada.descripcion == "Biomechanics team"
    assert guardada.modalidad is Modalidad.HIBRIDA
    assert guardada.fecha_publicacion == date(2026, 11, 17)  # la exacta no se sustituye
    assert guardada.fecha_exacta is True


def test_oferta_expirada_que_reaparece_vuelve_a_estar_activa(db):
    ejecutar_fuente(db, FuenteFalsa([oferta()]))
    ofertas_en(db)[0].estado = EstadoOferta.EXPIRADA
    db.commit()

    ejecutar_fuente(db, FuenteFalsa([oferta()]))
    db.expire_all()
    assert ofertas_en(db)[0].estado is EstadoOferta.ACTIVA


def test_la_misma_oferta_dos_veces_en_una_ejecucion_se_guarda_una_vez(db):
    ejecucion = ejecutar_fuente(db, FuenteFalsa([oferta(), oferta(titulo="Otro")]))
    assert ejecucion.ofertas_nuevas == 1
    assert len(ofertas_en(db)) == 1


def test_si_la_fuente_falla_no_guarda_nada_y_anota_el_motivo(db):
    fuente = FuenteFalsa([oferta("a")], error=ConnectionError("429 Too Many Requests"))
    ejecucion = ejecutar_fuente(db, fuente)

    assert ejecucion.estado is EstadoEjecucion.FALLIDA
    assert "429 Too Many Requests" in ejecucion.error
    assert ejecucion.fin is not None
    assert ofertas_en(db) == []  # todo o nada


def test_un_fallo_no_afecta_a_las_demas_fuentes(db):
    ejecutar_fuente(db, FuenteFalsa([], error=RuntimeError("caído"), nombre="Philips"))
    ejecutar_fuente(db, FuenteFalsa([oferta()]))

    assert len(ofertas_en(db)) == 1
    estados = db.scalars(select(EjecucionBusqueda.estado).order_by(EjecucionBusqueda.id)).all()
    assert estados == [EstadoEjecucion.FALLIDA, EstadoEjecucion.COMPLETADA]
    assert db.scalar(select(func.count()).select_from(EjecucionBusqueda)) == 2
