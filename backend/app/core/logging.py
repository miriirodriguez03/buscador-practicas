"""Configuración del logging de la aplicación."""
import logging

FORMATO = "%(asctime)s %(levelname)-8s %(name)s: %(message)s"


def configurar_logging(nivel: str) -> None:
    """Configura el logging raíz con un formato común para toda la app."""
    logging.basicConfig(level=nivel, format=FORMATO, force=True)
