"""Estado del documento abierto, compartido por los presentadores. No importa Qt.

Antes eran atributos de `MainWindow` (`path`, `dirty`, `datos`…). La ventana los sigue exponiendo con los mismos
nombres, como propiedades de este objeto (los `test_*_qt.py` los leen y los ponen).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from .. import document


def _datos_por_defecto() -> dict[str, Any]:
    """Los de un documento nuevo: los nombres de estilos, resaltados y colores, en el idioma de la interfaz."""
    return document.datos_nuevos()


@dataclass
class EstadoDocumento:
    path: Path | None = None
    dirty: bool = False
    datos: dict[str, Any] = field(default_factory=_datos_por_defecto)  # se guardan con el documento
    resaltado_actual: str = ""  # el último resaltado usado (lo aplica el botón de la barra)
    color_actual: str = ""
    cambios: int = 0  # sube con cada cambio del documento
    cambios_copia: int = 0  # los que tenía la última copia de autorrecuperación
    caracteres: int = 0  # los del último recuento (para el umbral de los paneles)

    def __post_init__(self) -> None:
        if not self.resaltado_actual:
            self.resaltado_actual = self.datos["resaltados"][0]["id"]
        if not self.color_actual:
            self.color_actual = self.datos["colores"][0]["id"]

    def marcar_modificado(self) -> bool:
        """Cuenta un cambio. Devuelve True si el documento estaba limpio (y hay que repintar el título)."""
        self.cambios += 1
        if self.dirty:
            return False
        self.dirty = True
        return True
