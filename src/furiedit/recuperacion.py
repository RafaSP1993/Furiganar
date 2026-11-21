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
import json
import os
import time
import uuid
from pathlib import Path
from typing import Callable

from . import document

CARPETA = "recuperacion"  # dentro de la carpeta de datos de la app


def nuevo_id() -> str:
    """Identificador de una ventana: sirve de nombre de archivo."""
    return uuid.uuid4().hex[:12]


def _escribir(ruta: Path, texto: str) -> None:
    """Escribe de una vez: primero en un temporal y luego se cambia el nombre.
    Si el programa se cae a medias, queda la copia anterior entera."""
    temporal = ruta.with_name(ruta.name + ".tmp")
    temporal.write_text(texto, encoding="utf-8")
    os.replace(temporal, ruta)


def guardar(carpeta: Path, ident: str, html: str, datos: dict | None,
            ruta: str | None) -> None:
    """Deja (o renueva) la copia de la ventana ident."""
    carpeta = Path(carpeta)
    carpeta.mkdir(parents=True, exist_ok=True)
    destino = carpeta / f"{ident}.html"
    temporal = carpeta / f"{ident}.html.tmp"
    document.save(str(temporal), html, datos)
    os.replace(temporal, destino)
    meta = {"ruta": ruta or "", "fecha": time.time()}
    _escribir(carpeta / f"{ident}.json", json.dumps(meta, ensure_ascii=False))


def borrar(carpeta: Path, ident: str) -> None:
    """Quita la copia de la ventana ident (si no la hay, no pasa nada)."""
    for sufijo in (".html", ".json", ".html.tmp", ".json.tmp"):
        try:
            (Path(carpeta) / f"{ident}{sufijo}").unlink()
        except FileNotFoundError:
            pass


def pendientes(carpeta: Path, abierta: Callable[[str], bool]) -> list[dict]:
    """Copias que dejó una ventana que ya no está abierta, la más nueva primero.

    abierta(id) dice si la ventana de esa copia sigue abierta (otro FuriEdit a
    la vez): sus copias no se ofrecen. Cada elemento: {"id", "ruta" (texto,
    "" si no tenía nombre), "fecha" (segundos desde 1970)}. Una copia sin sus
    dos archivos o con el .json estropeado no se ofrece.
    """
    carpeta = Path(carpeta)
    if not carpeta.is_dir():
        return []
    out = []
    for html in carpeta.glob("*.html"):
        ident = html.stem
        meta_ruta = carpeta / f"{ident}.json"
        if not meta_ruta.is_file() or abierta(ident):
            continue
        try:
            meta = json.loads(meta_ruta.read_text(encoding="utf-8"))
            fecha = float(meta.get("fecha", 0))
            ruta = str(meta.get("ruta") or "")
        except (OSError, ValueError, AttributeError, TypeError):
            continue
        out.append({"id": ident, "ruta": ruta, "fecha": fecha})
    out.sort(key=lambda p: p["fecha"], reverse=True)
    return out


def cargar(carpeta: Path, ident: str) -> tuple[str, dict]:
    """(contenido del editor, datos del documento) de una copia.
    Lanza OSError o ValueError si no se puede leer."""
    return document.load(str(Path(carpeta) / f"{ident}.html"))
