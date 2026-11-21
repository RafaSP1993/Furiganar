"""Diccionario personal: lecturas fijas del usuario (nombres, lecturas raras…). No importa Qt.

Se guarda como JSON {palabra: lectura} en la carpeta de datos del usuario (la
elige la interfaz) y se aplica al poner furigana automático, antes que la tabla
de preferencias, el modelo y el diccionario de MeCab (readings.personal).
"""
import json
from pathlib import Path

from . import readings
from .readings import kata_to_hira


def limpiar(entradas: dict[str, str]) -> dict[str, str]:
    """Quita espacios y entradas vacías; las lecturas quedan en hiragana."""
    out = {}
    for palabra, lectura in entradas.items():
        palabra, lectura = palabra.strip(), kata_to_hira(lectura.strip())
        if palabra and lectura:
            out[palabra] = lectura
    return out


def cargar(ruta: Path) -> dict[str, str]:
    """Entradas guardadas ({} si no hay archivo o está dañado)."""
    try:
        datos = json.loads(ruta.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    if not isinstance(datos, dict):
        return {}
    return limpiar({k: v for k, v in datos.items() if isinstance(k, str) and isinstance(v, str)})


def guardar(ruta: Path, entradas: dict[str, str]) -> None:
    ruta.parent.mkdir(parents=True, exist_ok=True)
    texto = json.dumps(dict(sorted(limpiar(entradas).items())), ensure_ascii=False, indent=1)
    ruta.write_text(texto + "\n", encoding="utf-8")


def activar(entradas: dict[str, str]) -> None:
    """Hace que el furigana automático use estas entradas."""
    readings.personal = limpiar(entradas)
