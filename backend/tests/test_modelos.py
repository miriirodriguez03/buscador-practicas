"""Tests de los modelos: relaciones, restricciones y valores por defecto."""
from datetime import UTC, datetime, timedelta, timezone

import pytest
from sqlalchemy import func, select, text
from sqlalchemy.exc import IntegrityError, StatementError

from app.db.base import ahora_utc
from app.models import (
    EstadoOferta,
    EstadoUsuarioOferta,
    Habilidad,
    Modalidad,
    NivelHabilidad,
    Oferta,
    Perfil,
    PerfilHabilidad,
    PreferenciasBusqueda,
    Usuario,
    UsuarioOferta,
)


def nueva_oferta(**datos) -> Oferta:
    valores = {
        "fuente": "workday",
        "id_externo": "Philips/Intern_1",
        "huella": "abc123",
        "empresa": "Philips",
        "titulo": "R&D Intern",
        "url": "https://philips.wd3.myworkdayjobs.com/job/1",
    }
    return Oferta(**(valores | datos))


def contar(db, modelo) -> int:
    return db.scalar(select(func.count()).select_from(modelo))


def test_usuario_con_perfil_habilidades_y_preferencias(db):
    python = Habilidad(nombre="Python", clave="python", categoria="programacion")
    usuario = Usuario(
        nombre="Miriam",
        perfil=Perfil(
            titulacion="Máster en Ingeniería Biomecánica y Dispositivos Médicos",
            idiomas=[{"idioma": "Inglés", "nivel": "C1"}],
            habilidades=[PerfilHabilidad(habilidad=python, nivel=NivelHabilidad.AVANZADO)],
        ),
        preferencias=PreferenciasBusqueda(ubicaciones=["Madrid", "Barcelona"]),
    )
    db.add(usuario)
    db.commit()
    db.expire_all()

    guardado = db.scalar(select(Usuario))
    assert guardado.perfil.idiomas == [{"idioma": "Inglés", "nivel": "C1"}]
    assert guardado.perfil.habilidades[0].habilidad.nombre == "Python"
    assert guardado.perfil.habilidades[0].nivel is NivelHabilidad.AVANZADO
    assert guardado.preferencias.ubicaciones == ["Madrid", "Barcelona"]
    assert guardado.preferencias.palabras_excluidas == []  # valor por defecto
    assert guardado.created_at is not None


def test_oferta_valores_por_defecto(db):
    db.add(nueva_oferta())
    db.commit()
    oferta = db.scalar(select(Oferta))
    assert oferta.modalidad is Modalidad.DESCONOCIDA
    assert oferta.estado is EstadoOferta.ACTIVA
    assert oferta.fecha_exacta is False
    assert oferta.primera_vez is not None


def test_enum_se_guarda_como_texto_legible(db):
    db.add(nueva_oferta(modalidad=Modalidad.HIBRIDA))
    db.commit()
    assert db.scalar(text("SELECT modalidad FROM ofertas")) == "hibrida"


def test_no_se_admite_una_modalidad_inventada(db):
    db.add(nueva_oferta(modalidad="teletrabajo"))
    with pytest.raises(StatementError):
        db.commit()


def test_misma_oferta_de_la_misma_fuente_no_se_duplica(db):
    db.add_all([nueva_oferta(), nueva_oferta(titulo="Otro título")])
    with pytest.raises(IntegrityError):
        db.commit()


def test_mismo_id_externo_en_otra_fuente_si_se_admite(db):
    db.add_all([nueva_oferta(), nueva_oferta(fuente="adzuna")])
    db.commit()
    assert contar(db, Oferta) == 2


def test_puntuacion_debe_estar_entre_0_y_100(db):
    usuario, oferta = Usuario(nombre="Miriam"), nueva_oferta()
    db.add(UsuarioOferta(usuario=usuario, oferta=oferta, puntuacion=120))
    with pytest.raises(IntegrityError):
        db.commit()


def test_una_oferta_solo_aparece_una_vez_por_usuario(db):
    usuario, oferta = Usuario(nombre="Miriam"), nueva_oferta()
    db.add_all([UsuarioOferta(usuario=usuario, oferta=oferta) for _ in range(2)])
    with pytest.raises(IntegrityError):
        db.commit()


def test_estado_de_usuario_por_defecto_es_nueva(db):
    db.add(UsuarioOferta(usuario=Usuario(nombre="Miriam"), oferta=nueva_oferta(), puntuacion=78.5))
    db.commit()
    uo = db.scalar(select(UsuarioOferta))
    assert uo.estado is EstadoUsuarioOferta.NUEVA
    assert uo.desglose_puntuacion == {}


def test_borrar_usuario_borra_sus_datos_pero_no_las_ofertas(db):
    """Comprueba el borrado en cascada de la propia base de datos (claves foráneas activas)."""
    usuario = Usuario(nombre="Miriam", perfil=Perfil(), preferencias=PreferenciasBusqueda())
    db.add(UsuarioOferta(usuario=usuario, oferta=nueva_oferta()))
    db.commit()

    db.execute(text("DELETE FROM usuarios"))  # SQL directo: no interviene el ORM
    db.commit()

    assert contar(db, Perfil) == 0
    assert contar(db, PreferenciasBusqueda) == 0
    assert contar(db, UsuarioOferta) == 0
    assert contar(db, Oferta) == 1


def test_updated_at_cambia_al_modificar(db):
    db.add(nueva_oferta())
    db.commit()
    oferta = db.scalar(select(Oferta))
    # Fecha antigua puesta a mano: en Windows el reloj avanza cada ~15 ms y, si los dos
    # commits caen en el mismo «tic», la fecha no cambiaría aunque onupdate funcione.
    antes = datetime(2020, 1, 1, tzinfo=UTC)
    oferta.updated_at = antes  # al asignarla a mano, onupdate no la sobrescribe
    db.commit()
    assert oferta.updated_at == antes
    oferta.titulo = "Biomedical Engineering Intern"
    db.commit()
    assert oferta.updated_at > antes


def test_fechas_leidas_de_sqlite_conservan_la_zona_utc(db):
    db.add(nueva_oferta())
    db.commit()
    db.expire_all()  # obliga a leer de la base de datos
    oferta = db.scalar(select(Oferta))
    assert oferta.ultima_vez.tzinfo is not None
    assert ahora_utc() - oferta.ultima_vez < timedelta(minutes=1)


def test_fecha_en_otra_zona_se_guarda_convertida_a_utc(db):
    madrid = timezone(timedelta(hours=1))
    db.add(nueva_oferta(primera_vez=datetime(2026, 11, 29, 10, 0, tzinfo=madrid)))
    db.commit()
    db.expire_all()
    assert db.scalar(select(Oferta)).primera_vez == datetime(2026, 11, 29, 9, 0, tzinfo=UTC)


def test_fecha_sin_zona_horaria_se_rechaza(db):
    db.add(nueva_oferta(primera_vez=datetime(2026, 11, 29, 10, 0)))
    with pytest.raises(StatementError):
        db.commit()
