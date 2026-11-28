"""Trabajos pesados en segundo plano (Fase 2): MeCab, el modelo de lecturas y el análisis gramatical.

La función se ejecuta en un hilo de QThreadPool; el resultado vuelve al hilo de la interfaz por una señal
(conexión en cola, porque el gestor vive en el hilo de la interfaz). De cada clase de trabajo ("furigana",
"analisis") solo vale el último pedido: cada uno lleva un turno y los resultados de turnos viejos se
descartan sin llamar a nadie. Que el documento no haya cambiado mientras tanto lo comprueba el editor
(la versión `cambios` de editor.html): eso no lo puede saber este módulo.

MeCab va con un candado (readings.ReadingAnalyzer.tokens): el hilo de la interfaz (el furigana del IME)
y el de los trabajos no lo usan a la vez.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from PySide6.QtCore import QObject, QRunnable, QThreadPool, Signal, Slot

from ..log import get_logger

logger = get_logger(__name__)


class _Senales(QObject):
    """Las señales de un trabajo: un QRunnable no es un QObject y no puede tenerlas."""

    terminado = Signal(str, int, object)
    fallado = Signal(str, int, object)


class _Trabajo(QRunnable):
    def __init__(self, clave: str, turno: int, funcion: Callable[[], Any], senales: _Senales) -> None:
        super().__init__()
        self.clave, self.turno, self.funcion, self.senales = clave, turno, funcion, senales

    def run(self) -> None:  # en el hilo del trabajo
        try:
            resultado = self.funcion()
        except Exception as err:  # se entrega al hilo de la interfaz, que decide qué enseñar
            self.senales.fallado.emit(self.clave, self.turno, err)
        else:
            self.senales.terminado.emit(self.clave, self.turno, resultado)


class Trabajos(QObject):
    """Lanza funciones en segundo plano; de cada clave solo se entrega el último pedido."""

    def __init__(self, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self._pool = QThreadPool(self)
        self._turnos: dict[str, int] = {}
        # (clave, turno) -> (al_terminar, al_fallar, señales): las señales se guardan hasta la entrega.
        self._pendientes: dict[tuple[str, int], tuple[Callable[[Any], None], Callable[[Exception], None],
                                                      _Senales]] = {}

    def lanzar(
        self,
        clave: str,
        funcion: Callable[[], Any],
        al_terminar: Callable[[Any], None],
        al_fallar: Callable[[Exception], None],
    ) -> int:
        """Ejecuta funcion() en segundo plano. al_terminar(resultado) o al_fallar(error) se llaman en el hilo
        de la interfaz, y solo si no se ha lanzado otro trabajo con la misma clave después."""
        turno = self._turnos.get(clave, 0) + 1
        self._turnos[clave] = turno
        senales = _Senales()
        senales.terminado.connect(self._al_terminar)
        senales.fallado.connect(self._al_fallar)
        self._pendientes[(clave, turno)] = (al_terminar, al_fallar, senales)
        self._pool.start(_Trabajo(clave, turno, funcion, senales))
        return turno

    def descartar(self, clave: str) -> bool:
        """Olvida el trabajo de esa clave que esté en marcha: su resultado no se entregará.
        Devuelve si había alguno. (El hilo no se para: acaba y su resultado se tira.)"""
        habia = self.ocupado(clave)
        self._turnos[clave] = self._turnos.get(clave, 0) + 1
        for k in [k for k in self._pendientes if k[0] == clave]:
            del self._pendientes[k]
        return habia

    def ocupado(self, clave: str) -> bool:
        """¿Hay un trabajo de esa clave sin entregar?"""
        return any(c == clave for c, _ in self._pendientes)

    def esperar(self, ms: int = 3000) -> bool:
        """Espera a que acaben los trabajos en marcha (al cerrar la ventana)."""
        return bool(self._pool.waitForDone(ms))

    def _recoger(self, clave: str, turno: int) -> tuple[Callable[[Any], None], Callable[[Exception], None]] | None:
        pendiente = self._pendientes.pop((clave, turno), None)
        if pendiente is None or turno != self._turnos.get(clave):
            if pendiente is not None:
                logger.debug("Resultado descartado de %s (turno %d): hay uno más nuevo.", clave, turno)
            return None
        return pendiente[0], pendiente[1]

    @Slot(str, int, object)
    def _al_terminar(self, clave: str, turno: int, resultado: object) -> None:
        recogido = self._recoger(clave, turno)
        if recogido:
            recogido[0](resultado)

    @Slot(str, int, object)
    def _al_fallar(self, clave: str, turno: int, error: object) -> None:
        recogido = self._recoger(clave, turno)
        if recogido:
            recogido[1](error if isinstance(error, Exception) else RuntimeError(str(error)))
