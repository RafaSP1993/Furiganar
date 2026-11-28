"""Configuración centralizada de logging para FuriEdit."""

import logging
import sys

PACKAGE_LOGGER = "furiedit"


def get_logger(name: str) -> logging.Logger:
    """Devuelve un logger hijo del logger raíz del paquete."""
    return logging.getLogger(name)


def configure_logging(level: int = logging.INFO) -> None:
    """Configura el logging de la aplicación de escritorio."""
    root = logging.getLogger(PACKAGE_LOGGER)
    if root.handlers:
        root.setLevel(level)
        return
    handler = logging.StreamHandler(sys.stderr)
    handler.setFormatter(
        logging.Formatter("%(asctime)s [%(levelname)s] %(name)s: %(message)s", datefmt="%H:%M:%S")
    )
    root.addHandler(handler)
    root.setLevel(level)


logging.getLogger(PACKAGE_LOGGER).addHandler(logging.NullHandler())
