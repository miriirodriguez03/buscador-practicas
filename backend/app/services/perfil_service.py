"""Gestión del usuario, su perfil, sus habilidades y sus preferencias de búsqueda.

El MVP tiene un único usuario: el primero (y único) de la tabla `usuarios`.
"""
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.models import Habilidad, Perfil, PerfilHabilidad, PreferenciasBusqueda, Usuario
from app.schemas.perfil import (
    HabilidadEntrada,
    HabilidadSalida,
    PerfilEntrada,
    PerfilSalida,
    PreferenciasEntrada,
)
from app.utils.texto import normalizar


def obtener_usuario(db: Session) -> Usuario | None:
    consulta = (
        select(Usuario)
        .order_by(Usuario.id)
        .limit(1)
        .options(
            selectinload(Usuario.perfil)
            .selectinload(Perfil.habilidades)
            .selectinload(PerfilHabilidad.habilidad),
            selectinload(Usuario.preferencias),
        )
    )
    return db.scalar(consulta)


def guardar_perfil(db: Session, datos: PerfilEntrada) -> Usuario:
    """Crea el usuario y su perfil si no existen; si existen, sustituye sus datos.

    Las habilidades no se tocan aquí (tienen su propio endpoint).
    """
    usuario = obtener_usuario(db)
    if usuario is None:
        usuario = Usuario(nombre=datos.nombre)
        db.add(usuario)
    if usuario.perfil is None:
        usuario.perfil = Perfil()

    usuario.nombre = datos.nombre
    usuario.email = datos.email
    perfil = usuario.perfil
    perfil.titulacion = datos.titulacion
    perfil.universidad = datos.universidad
    perfil.anio_fin_estudios = datos.anio_fin_estudios
    perfil.experiencia = datos.experiencia
    perfil.idiomas = [idioma.model_dump() for idioma in datos.idiomas]
    perfil.cv_texto = datos.cv_texto

    db.commit()
    return usuario


def _obtener_o_crear_habilidad(db: Session, datos: HabilidadEntrada) -> Habilidad:
    clave = normalizar(datos.nombre)
    habilidad = db.scalar(select(Habilidad).where(Habilidad.clave == clave))
    if habilidad is None:
        habilidad = Habilidad(nombre=" ".join(datos.nombre.split()), clave=clave)
        db.add(habilidad)
    if datos.categoria and not habilidad.categoria:
        habilidad.categoria = datos.categoria
    return habilidad


def reemplazar_habilidades(
    db: Session, usuario: Usuario, habilidades: list[HabilidadEntrada]
) -> Usuario:
    """Deja en el perfil exactamente las habilidades indicadas.

    Las que se repiten ("Python" y "python") cuentan una vez: con el nombre tal como se
    escribió la primera vez y el nivel de la última.
    Las habilidades nuevas se añaden al catálogo, que comparten perfil y ofertas.
    """
    perfil = usuario.perfil
    actuales = {ph.habilidad.clave: ph for ph in perfil.habilidades}

    deseadas: dict[str, HabilidadEntrada] = {}
    for datos in habilidades:
        clave = normalizar(datos.nombre)
        if clave in deseadas:
            datos = deseadas[clave].model_copy(update={"nivel": datos.nivel})
        deseadas[clave] = datos

    # Se actualizan en su sitio las que ya tenía, en vez de borrar y volver a crear:
    # así no se intenta insertar una fila con la misma clave primaria que una que se borra.
    for clave, ph in actuales.items():
        if clave not in deseadas:
            perfil.habilidades.remove(ph)
    for clave, datos in deseadas.items():
        if clave in actuales:
            actuales[clave].nivel = datos.nivel
        else:
            habilidad = _obtener_o_crear_habilidad(db, datos)
            perfil.habilidades.append(PerfilHabilidad(habilidad=habilidad, nivel=datos.nivel))

    db.commit()
    return usuario


def borrar_datos(db: Session, usuario: Usuario) -> None:
    """Borra el usuario con su perfil, preferencias y estados de ofertas.

    Las ofertas y el catálogo de habilidades no son datos personales y se conservan.
    """
    db.delete(usuario)
    db.commit()


def guardar_preferencias(
    db: Session, usuario: Usuario, datos: PreferenciasEntrada
) -> PreferenciasBusqueda:
    if usuario.preferencias is None:
        usuario.preferencias = PreferenciasBusqueda()
    preferencias = usuario.preferencias
    preferencias.palabras_clave = datos.palabras_clave
    preferencias.palabras_excluidas = datos.palabras_excluidas
    preferencias.sectores = datos.sectores
    preferencias.ubicaciones = datos.ubicaciones
    preferencias.modalidades = datos.modalidades
    preferencias.duracion_max_meses = datos.duracion_max_meses
    db.commit()
    return preferencias


def a_salida(usuario: Usuario) -> PerfilSalida:
    perfil = usuario.perfil
    habilidades = sorted(perfil.habilidades, key=lambda ph: ph.habilidad.clave)
    return PerfilSalida(
        nombre=usuario.nombre,
        email=usuario.email,
        titulacion=perfil.titulacion,
        universidad=perfil.universidad,
        anio_fin_estudios=perfil.anio_fin_estudios,
        experiencia=perfil.experiencia,
        idiomas=perfil.idiomas,
        cv_texto=perfil.cv_texto,
        habilidades=[
            HabilidadSalida(
                nombre=ph.habilidad.nombre, nivel=ph.nivel, categoria=ph.habilidad.categoria
            )
            for ph in habilidades
        ],
        actualizado=max(usuario.updated_at, perfil.updated_at),
    )
