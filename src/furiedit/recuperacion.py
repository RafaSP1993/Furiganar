"""Autorrecuperación (Fase 6g): copias temporales del documento. No importa Qt.

Cada ventana abierta tiene un identificador y, mientras tiene cambios sin
guardar, deja cada 60 s (lo cuenta main_window.py) una copia en la carpeta de
recuperación (`%APPDATA%/FuriEdit/FuriEdit/recuperacion` en Windows):

- `<id>.html`: el documento, con el mismo formato que Guardar (document.save),
  así que también se puede abrir a mano con Archivo → Abrir;
- `<id>.json`: de qué archivo es (o nada, si no tenía nombre) y cuándo se hizo.

La copia se borra al guardar, al cerrar bien y al descartar el documento
(Nuevo, Abrir). Si al arrancar quedan copias de una ventana que ya no está
abierta, es que FuriEdit se cerró de golpe: se ofrecen para recuperarlas.
Saber si la ventana de una copia sigue abierta (puede haber dos FuriEdit a la
vez) es cosa de Qt (QLockFile): `pendientes` recibe esa pregunta como función.
"""

from __future__ import annotations

import contextlib
import time
import uuid
from collections.abc import Callable
from pathlib import Path
from typing import Any

from pydantic import ValidationError

from . import document
from .io_utils import atomic_write_text
from .log import get_logger
from .schemas import RecuperacionMeta

logger = get_logger(__name__)

CARPETA = "recuperacion"  # dentro de la carpeta de datos de la app


def nuevo_id() -> str:
    """Identificador de una ventana: sirve de nombre de archivo."""
    return uuid.uuid4().hex[:12]


def guardar(
    carpeta: Path,
    ident: str,
    html: str,
    datos: dict[str, Any] | None,
    ruta: str | None,
) -> None:
    """Deja (o renueva) la copia de la ventana ident."""
    carpeta = Path(carpeta)
    carpeta.mkdir(parents=True, exist_ok=True)
    document.save(str(carpeta / f"{ident}.html"), html, datos)
    meta = RecuperacionMeta(ruta=ruta or "", fecha=time.time())
    atomic_write_text(carpeta / f"{ident}.json", meta.model_dump_json(), encoding="utf-8")


def borrar(carpeta: Path, ident: str) -> None:
    """Quita la copia de la ventana ident (si no la hay, no pasa nada)."""
    for sufijo in (".html", ".json", ".html.tmp", ".json.tmp"):
        with contextlib.suppress(FileNotFoundError):
            (Path(carpeta) / f"{ident}{sufijo}").unlink()


def pendientes(carpeta: Path, abierta: Callable[[str], bool]) -> list[dict[str, Any]]:
    """Copias que dejó una ventana que ya no está abierta, la más nueva primero."""
    carpeta = Path(carpeta)
    if not carpeta.is_dir():
        return []
    out: list[dict[str, Any]] = []
    for html in carpeta.glob("*.html"):
        ident = html.stem
        meta_ruta = carpeta / f"{ident}.json"
        if not meta_ruta.is_file() or abierta(ident):
            continue
        try:
            meta = RecuperacionMeta.model_validate_json(meta_ruta.read_text(encoding="utf-8"))
        except (OSError, ValidationError, ValueError) as err:
            logger.warning("Metadatos de recuperación inválidos en %s: %s", meta_ruta, err)
            continue
        out.append({"id": ident, "ruta": meta.ruta, "fecha": meta.fecha})
    out.sort(key=lambda p: float(p["fecha"]), reverse=True)
    return out


def cargar(carpeta: Path, ident: str) -> tuple[str, dict[str, Any]]:
    """(contenido del editor, datos del documento) de una copia.
    Lanza OSError o ValueError si no se puede leer."""
    return document.load(str(Path(carpeta) / f"{ident}.html"))
