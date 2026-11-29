"""Busca ofertas en los portales de config.yaml y las guarda en la base de datos de la app.

Uso (desde la carpeta backend/):
    uv run python -m app.recopilar                      todas las empresas
    uv run python -m app.recopilar --empresa Philips    solo algunas (se puede repetir)
    uv run python -m app.recopilar --config otra.yaml   otro archivo de configuración

No crea issues ni toca ofertas_vistas.csv: eso sigue siendo cosa de buscar_ofertas.py.
"""
import argparse
import sys
from collections.abc import Callable
from datetime import date
from pathlib import Path

from buscador.config import ErrorConfig, cargar_config
from buscador.http import ClienteHttp
from sqlalchemy import inspect

from app.core.config import get_settings
from app.db.session import crear_engine, crear_session_factory
from app.models import EstadoEjecucion
from app.services.ingesta import ejecutar_fuente
from app.sources import ParametrosBusqueda, crear_fuente

CONFIG_POR_DEFECTO = Path(__file__).resolve().parents[2] / "config.yaml"


def _argumentos(argv: list[str] | None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        prog="python -m app.recopilar",
        description="Busca ofertas de prácticas y las guarda en la base de datos de la app.",
    )
    parser.add_argument(
        "--config", type=Path, default=CONFIG_POR_DEFECTO,
        help="archivo de configuración (por defecto, el config.yaml del repositorio)",
    )
    parser.add_argument(
        "--empresa", action="append", default=[], metavar="NOMBRE",
        help="consultar solo esta empresa (se puede repetir)",
    )
    return parser.parse_args(argv)


def main(
    argv: list[str] | None = None,
    *,
    enviar: Callable | None = None,  # los tests sustituyen la red por respuestas grabadas
    dormir: Callable | None = None,
    hoy: date | None = None,
    log: Callable[[str], None] = print,
) -> int:
    args = _argumentos(argv)
    hoy = hoy or date.today()

    try:
        config = cargar_config(args.config)
    except ErrorConfig as error:
        log(f"❌ {error}")
        return 2
    for aviso in config.avisos:
        log(f"⚠️  {aviso}")

    empresas = config.empresas
    if args.empresa:
        pedidas = {nombre.casefold() for nombre in args.empresa}
        empresas = [e for e in empresas if e.nombre.casefold() in pedidas]
        if not empresas:
            log(f"❌ Ninguna empresa de {args.config.name} se llama así: {', '.join(args.empresa)}")
            return 2

    engine = crear_engine(get_settings().database_url)
    if not inspect(engine).has_table("ofertas"):
        log("❌ La base de datos no está preparada. Ejecuta antes: uv run alembic upgrade head")
        engine.dispose()
        return 2

    cliente = ClienteHttp(pausa=config.ajustes.pausa, enviar=enviar, dormir=dormir, log=log)
    parametros = ParametrosBusqueda(
        terminos=config.terminos,
        palabras_titulo=config.palabras_titulo,
        palabras_excluidas=config.palabras_excluidas,
    )

    total_encontradas = total_nuevas = fallidas = 0
    with crear_session_factory(engine)() as db:
        for empresa in empresas:
            try:
                fuente = crear_fuente(
                    empresa, cliente, parametros, hoy, config.ajustes.max_por_termino
                )
            except ValueError as error:
                log(f"⏭️  {empresa.nombre}: se omite ({error})")
                continue

            ejecucion = ejecutar_fuente(db, fuente)
            if ejecucion.estado is EstadoEjecucion.FALLIDA:
                fallidas += 1
                log(f"⚠️  {empresa.nombre}: no se pudo consultar ({ejecucion.error})")
            else:
                total_encontradas += ejecucion.ofertas_encontradas
                total_nuevas += ejecucion.ofertas_nuevas
                log(f"✅ {empresa.nombre}: {ejecucion.ofertas_encontradas} prácticas, "
                    f"{ejecucion.ofertas_nuevas} nuevas")
    engine.dispose()

    log(f"\nTotal: {total_encontradas} prácticas encontradas, {total_nuevas} nuevas en la base "
        f"de datos. Empresas con error: {fallidas} de {len(empresas)}.")
    if cliente.respuestas:
        log(f"Respuestas de los portales: {cliente.resumen()}")
    return 1 if empresas and fallidas == len(empresas) else 0


if __name__ == "__main__":
    # Que los emojis y tildes no fallen si la salida se redirige a un archivo en Windows
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.exit(main())
