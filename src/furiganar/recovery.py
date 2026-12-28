"""Auto-recovery copies of the document, one for each window. Does not import Qt."""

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
from .schemas import RecoveryMeta

logger = get_logger(__name__)

RECOVERY_DIR = "recuperacion"


def new_id() -> str:
    """Return a new window id that works as a file name."""
    return uuid.uuid4().hex[:12]


def save(
    folder: Path,
    ident: str,
    html: str,
    data: dict[str, Any] | None,
    path: str | None,
) -> None:
    """Create or update the copy of window ``ident``."""
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    document.save(str(folder / f"{ident}.html"), html, data)
    meta = RecoveryMeta(ruta=path or "", fecha=time.time())
    atomic_write_text(folder / f"{ident}.json", meta.model_dump_json(), encoding="utf-8")


def delete(folder: Path, ident: str) -> None:
    """Delete the copy of window ``ident``, if any."""
    for suffix in (".html", ".json", ".html.tmp", ".json.tmp"):
        with contextlib.suppress(FileNotFoundError):
            (Path(folder) / f"{ident}{suffix}").unlink()


def pending(folder: Path, is_open: Callable[[str], bool]) -> list[dict[str, Any]]:
    """Return the copies of windows that are no longer open, newest first."""
    folder = Path(folder)
    if not folder.is_dir():
        return []
    out: list[dict[str, Any]] = []
    for html in folder.glob("*.html"):
        ident = html.stem
        meta_path = folder / f"{ident}.json"
        if not meta_path.is_file() or is_open(ident):
            continue
        try:
            meta = RecoveryMeta.model_validate_json(meta_path.read_text(encoding="utf-8"))
        except (OSError, ValidationError, ValueError) as err:
            logger.warning("Invalid recovery metadata in %s: %s", meta_path, err)
            continue
        out.append({"id": ident, "ruta": meta.ruta, "fecha": meta.fecha})
    out.sort(key=lambda item: float(item["fecha"]), reverse=True)
    return out


def load(folder: Path, ident: str) -> tuple[str, dict[str, Any]]:
    """Return ``(editor content, document data)`` of a copy."""
    return document.load(str(Path(folder) / f"{ident}.html"))
