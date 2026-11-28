"""Utilidades de entrada/salida atómica para proteger los archivos del usuario."""

import os
import tempfile
from pathlib import Path


def atomic_write_text(
    path: str | Path,
    content: str,
    encoding: str = "utf-8",
    newline: str | None = None,
) -> None:
    """Escribe ``content`` en ``path`` de forma atómica.

    Crea un archivo temporal en el mismo directorio, fuerza su escritura a disco
    y lo reemplaza mediante ``os.replace``. Si falla en cualquier punto, limpia
    el temporal y propaga la excepción sin corromper el archivo destino.
    """
    destino = Path(path)
    destino.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(
        dir=destino.parent,
        prefix=f".{destino.name}.",
        suffix=".tmp",
    )
    tmp_path = Path(tmp_name)
    try:
        with os.fdopen(fd, "w", encoding=encoding, newline=newline) as handle:
            handle.write(content)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(tmp_path, destino)
    except BaseException:
        tmp_path.unlink(missing_ok=True)
        raise
