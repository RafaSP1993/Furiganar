"""Archivo → Abrir reciente (RF-18): la lista guardada en las preferencias de la vista. No importa Qt (RNF-03).

Las reglas (el último primero, sin repetidos, diez como mucho, rutas comparadas sin mayúsculas en Windows) están en
`furiedit.recientes`; aquí solo se leen y se guardan con la clave de siempre de `QSettings` (RNF-08), por el
adaptador `ui.adaptadores.AjustesQt`.
"""

from __future__ import annotations

from pathlib import Path
from typing import Protocol

from .. import recientes

CLAVE = "archivos/recientes"


class AjustesConLectura(Protocol):
    """Las preferencias de la vista (`QSettings`), para leer y guardar."""

    def leer(self, clave: str) -> object: ...

    def guardar(self, clave: str, valor: object) -> None: ...


class RecentFilesService:
    def __init__(self, ajustes: AjustesConLectura) -> None:
        self._ajustes = ajustes

    def lista(self) -> list[str]:
        """La lista tal como está guardada, limpia (QSettings da un texto si solo hay uno, y None si no hay)."""
        return recientes.limpiar(self._ajustes.leer(CLAVE))

    def anadir(self, ruta: Path | str) -> None:
        """Un documento abierto o guardado va el primero."""
        self._ajustes.guardar(CLAVE, recientes.anadir(self.lista(), str(ruta)))

    def quitar(self, ruta: str) -> None:
        """Uno que ya no existe sale de la lista."""
        self._ajustes.guardar(CLAVE, recientes.quitar(self.lista(), ruta))


__all__ = ["CLAVE", "AjustesConLectura", "RecentFilesService"]
