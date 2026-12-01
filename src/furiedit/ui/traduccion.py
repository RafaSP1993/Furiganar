"""El idioma de la interfaz en la vista (RF-43; ADR-12): los rótulos que se vuelven a poner y la traducción de Qt.

- **`Rotulos`:** cada control con texto fijo (menús, acciones, barras, pistas…) se rotula con una función que lee
  `t()`; la ventana guarda esas funciones y `retraducir()` las vuelve a llamar al cambiar de idioma. Así el cambio es
  al momento y no se rehace nada: los `QAction` siguen siendo los mismos (con sus atajos, su estado y sus conexiones),
  y el editor y el documento no se tocan (RF-43, criterio 4).
- **`instalar_traduccion_qt`:** los textos propios de Qt (los botones Guardar y Cancelar, los diálogos de Abrir y
  Guardar…) salen de las traducciones que trae PySide6 (`qtbase_es`, `qtbase_ja`); en inglés no hace falta ninguna.
- **`aplicar_idioma_inicial`:** al arrancar, el idioma guardado en `QSettings` o, la primera vez, el de Windows si
  es uno de los tres (si no, inglés), que se guarda (RF-43, criterio 2).
"""

from collections.abc import Callable
from typing import Any

from PySide6.QtCore import QLibraryInfo, QLocale, QSettings, QTranslator
from PySide6.QtWidgets import QApplication

from .. import textos
from ..log import get_logger

logger = get_logger(__name__)

CLAVE_AJUSTES = "interfaz/idioma"

_traductor_qt: QTranslator | None = None


class Rotulos:
    """Las funciones que ponen los textos fijos de la ventana; `retraducir()` las vuelve a llamar."""

    def __init__(self) -> None:
        self._funciones: list[Callable[[], None]] = []

    def poner(self, funcion: Callable[[], None]) -> None:
        """Llama a `funcion` (que pone uno o más textos con `t()`) y la guarda para el próximo cambio de idioma."""
        funcion()
        self._funciones.append(funcion)

    def texto(self, control: Any, clave: str, **valores: object) -> None:
        self.poner(lambda: control.setText(textos.t(clave, **valores)))

    def pista(self, control: Any, clave: str, **valores: object) -> None:
        self.poner(lambda: control.setToolTip(textos.t(clave, **valores)))

    def titulo(self, control: Any, clave: str) -> None:
        """El título de un menú (`setTitle`) o de una barra o un panel (`setWindowTitle`)."""
        poner = control.setTitle if hasattr(control, "setTitle") else control.setWindowTitle
        self.poner(lambda: poner(textos.t(clave)))

    def retraducir(self) -> None:
        """Vuelve a poner todos los textos en el idioma actual. Los controles que Qt ya ha borrado se olvidan."""
        vivas = []
        for funcion in self._funciones:
            try:
                funcion()
            except RuntimeError:  # «Internal C++ object already deleted»: el control ya no existe
                continue
            vivas.append(funcion)
        self._funciones = vivas


def instalar_traduccion_qt(codigo: str) -> None:
    """Cambia la traducción de los textos propios de Qt al idioma `codigo` (H-32: antes, solo el español)."""
    global _traductor_qt
    app = QApplication.instance()
    if app is None:
        return
    if _traductor_qt is not None:
        app.removeTranslator(_traductor_qt)
        _traductor_qt = None
    if codigo == "en":
        return  # Qt ya está en inglés
    traductor = QTranslator(app)
    carpeta = QLibraryInfo.path(QLibraryInfo.LibraryPath.TranslationsPath)
    if traductor.load(QLocale(codigo), "qtbase", "_", carpeta):
        app.installTranslator(traductor)
        _traductor_qt = traductor
    else:
        logger.warning("No está la traducción de Qt «qtbase_%s» en %s.", codigo, carpeta)


def idioma_inicial(ajustes: QSettings) -> str:
    """El idioma guardado o, la primera vez, el de Windows (si no es uno de los tres, inglés), y se guarda."""
    guardado = str(ajustes.value(CLAVE_AJUSTES, "") or "")
    if guardado in textos.IDIOMAS:
        return guardado
    codigo = textos.idioma_de_locale(QLocale.system().name())
    ajustes.setValue(CLAVE_AJUSTES, codigo)
    return codigo


def aplicar_idioma_inicial(ajustes: QSettings) -> None:
    """Al arrancar la app (`main.py`), antes de crear la ventana."""
    codigo = idioma_inicial(ajustes)
    textos.poner_idioma(codigo)
    instalar_traduccion_qt(codigo)


def cambiar_idioma(ajustes: QSettings, codigo: str) -> None:
    """Ver → Idioma: la tabla de textos, la traducción de Qt y `QSettings`. La ventana se retraduce después."""
    textos.poner_idioma(codigo)
    ajustes.setValue(CLAVE_AJUSTES, codigo)
    instalar_traduccion_qt(codigo)
