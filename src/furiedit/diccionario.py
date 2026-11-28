"""Diccionario personal: lecturas fijas del usuario (nombres, lecturas raras…). No importa Qt.

Se guarda como JSON {palabra: lectura} en la carpeta de datos del usuario (la
elige la interfaz) y se aplica al poner furigana automático, antes que la tabla
de preferencias, el modelo y el diccionario de MeCab (readings.diccionario_personal()).
"""

import json
from pathlib import Path

from . import readings
from .io_utils import atomic_write_text
from .log import get_logger
from .readings import PersonalDictionaryService, kata_to_hira

__all__ = ["PersonalDictionaryService", "activar", "cargar", "guardar", "limpiar"]

logger = get_logger(__name__)


def limpiar(entradas: dict[str, str]) -> dict[str, str]:
    """Quita espacios y entradas vacías; las lecturas quedan en hiragana."""
    out: dict[str, str] = {}
    for palabra, lectura in entradas.items():
        palabra, lectura = palabra.strip(), kata_to_hira(lectura.strip())
        if palabra and lectura:
            out[palabra] = lectura
    return out


def cargar(ruta: Path) -> dict[str, str]:
    """Entradas guardadas ({} si no hay archivo o está dañado)."""
    if not ruta.exists():
        return {}
    try:
        datos = json.loads(ruta.read_text(encoding="utf-8"))
    except (OSError, ValueError) as err:
        logger.warning("No se pudo leer el diccionario personal %s: %s", ruta, err)
        return {}
    if not isinstance(datos, dict):
        logger.warning("Formato inválido en diccionario personal %s: se esperaba un objeto JSON.", ruta)
        return {}
    return limpiar({k: v for k, v in datos.items() if isinstance(k, str) and isinstance(v, str)})


def guardar(ruta: Path, entradas: dict[str, str]) -> None:
    texto = json.dumps(dict(sorted(limpiar(entradas).items())), ensure_ascii=False, indent=1)
    atomic_write_text(ruta, texto + "\n", encoding="utf-8")


def activar(entradas: dict[str, str]) -> None:
    """Hace que el furigana automático use estas entradas."""
    readings.diccionario_personal().actualizar(entradas)
