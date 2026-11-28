"""Avisos que el editor manda a Python. No importa Qt.

Hoy el editor avisa cambiando su título (`mod:N`, `furi:N`, `f2:`, `sel:`, `pag:`, `marcas:`). En la 6i.3 pasan a
señales del puente (ADR-22): lo único que cambia es quién llama a los métodos `al_*` del presentador; esta función
y el `Aviso` desaparecen.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

TipoAviso = Literal["furi", "f2", "sel", "pag", "marcas", "mod"]
_TIPOS: tuple[TipoAviso, ...] = ("furi", "f2", "sel", "pag", "marcas", "mod")


@dataclass(frozen=True)
class Aviso:
    tipo: TipoAviso
    valor: int | None = None  # solo `furi:N`: el pendiente que hay que leer


def parsear_aviso(titulo: str) -> Aviso | None:
    """El aviso del título del editor, o None si no es ninguno (el título normal de la página)."""
    for tipo in _TIPOS:
        if not titulo.startswith(tipo + ":"):
            continue
        if tipo != "furi":
            return Aviso(tipo)
        try:
            return Aviso("furi", int(titulo[len("furi:"):]))
        except ValueError:  # «furi:» sin número: no hay pendiente que leer
            return None
    return None
