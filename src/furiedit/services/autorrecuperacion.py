"""Las copias de autorrecuperación de una ventana (RF-19, RNF-08). No importa Qt (RNF-03).

Las reglas de las copias (dónde, con qué formato, cuáles quedan de un cierre brusco) están en
`furiedit.recuperacion`. Este servicio guarda lo que es de una ventana: su carpeta, su identificador y su candado.

**El candado** dice a otro FuriEdit que esta ventana sigue abierta (RF-19, criterio 4): mientras el proceso vive,
nadie más lo puede tomar; si FuriEdit se cerró de golpe, el archivo se queda en disco pero se puede tomar. Es un
`QLockFile` (`ui.candado.CandadoQt`); aquí llega como una función que crea un candado para una ruta.
"""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path
from typing import Any, Protocol

from .. import recuperacion
from ..log import get_logger

logger = get_logger(__name__)


class Candado(Protocol):
    def tomar(self) -> bool:
        """Lo toma si está libre (o si su proceso ya no existe). Devuelve si lo ha tomado."""
        ...

    def soltar(self) -> None:
        """Lo suelta y borra su archivo."""
        ...


CrearCandado = Callable[[Path], Candado]


class AutoRecoveryService:
    def __init__(self, carpeta: Path, crear_candado: CrearCandado, ident: str | None = None) -> None:
        self.carpeta = Path(carpeta)
        self.ident = ident or recuperacion.nuevo_id()  # el de esta ventana: da nombre a sus archivos
        self._crear_candado = crear_candado
        self._candado: Candado | None = None

    def _ruta_candado(self, ident: str) -> Path:
        return self.carpeta / f"{ident}.lock"

    def tomar_candado(self) -> None:
        """Al abrir la ventana. Si la carpeta no se puede crear, la app sigue sin copias (RF-19, criterio 5)."""
        try:
            self.carpeta.mkdir(parents=True, exist_ok=True)
            self._candado = self._crear_candado(self._ruta_candado(self.ident))
            self._candado.tomar()
        except OSError as err:
            logger.warning("No se pudo crear el candado de autorrecuperación: %s", err)

    def soltar_candado(self) -> None:
        """Al cerrar bien la ventana."""
        if self._candado is not None:
            self._candado.soltar()

    def ventana_abierta(self, ident: str) -> bool:
        """¿Sigue abierta la ventana de esa copia (en este u otro FuriEdit)?

        Si su candado se puede tomar, su proceso ya no existe: se suelta (y se borra) y la copia es de un cierre
        brusco."""
        if ident == self.ident:
            return True
        candado = self._crear_candado(self._ruta_candado(ident))
        if candado.tomar():
            candado.soltar()
            return False
        return True

    def guardar(self, html: str, datos: dict[str, Any] | None, ruta: str | None) -> None:
        """Deja (o renueva) la copia de esta ventana. Lanza OSError si no puede."""
        recuperacion.guardar(self.carpeta, self.ident, html, datos, ruta)

    def borrar(self) -> None:
        """Quita la copia de esta ventana (si no la hay, no pasa nada)."""
        recuperacion.borrar(self.carpeta, self.ident)

    def pendientes(self) -> list[dict[str, Any]]:
        """Las copias de ventanas que ya no están abiertas, la más nueva primero."""
        return recuperacion.pendientes(self.carpeta, self.ventana_abierta)

    def cargar(self, ident: str) -> tuple[str, dict[str, Any]]:
        """(contenido, datos) de una copia. Lanza OSError o ValueError si no se puede leer."""
        return recuperacion.cargar(self.carpeta, ident)

    def descartar(self, ident: str) -> None:
        """Borra la copia de otra ventana (Descartar, o ya reasignada a esta)."""
        recuperacion.borrar(self.carpeta, ident)


__all__ = ["AutoRecoveryService", "Candado", "CrearCandado"]
