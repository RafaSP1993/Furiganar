"""El candado de autorrecuperación sobre `QLockFile` (RF-19, criterio 4): el `Candado` de
`services.autorrecuperacion`.

Vale mientras viva el proceso (`setStaleLockTime(0)`), no 30 s: si FuriEdit se cerró de golpe, el archivo se queda en
disco pero `QLockFile` ve que su proceso ya no existe y otra ventana lo puede tomar.
"""

from pathlib import Path

from PySide6.QtCore import QLockFile


class CandadoQt:
    def __init__(self, ruta: Path) -> None:
        self._candado = QLockFile(str(ruta))
        self._candado.setStaleLockTime(0)

    def tomar(self) -> bool:
        return self._candado.tryLock(0)

    def soltar(self) -> None:
        self._candado.unlock()  # también borra el archivo
