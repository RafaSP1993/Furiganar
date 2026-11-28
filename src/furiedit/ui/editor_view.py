"""La vista del editor: `editor.html` en un `QWebEngineView`, y los tres caminos por los que Python le habla hoy.

Sale de `main_window.py` en F3.4. `EDITOR_HTML` es el único sitio con la ruta del editor (H-33). Los tres caminos
(`js`, `js_json` y `js_valor`) son los mismos de siempre; los usa `adaptadores.EditorWeb` y, en la 6i.3, los
sustituye el puente `QWebChannel` (ADR-22).
"""
import json
from pathlib import Path

from PySide6.QtCore import QPoint, QUrl, Signal
from PySide6.QtWebEngineCore import QWebEnginePage
from PySide6.QtWebEngineWidgets import QWebEngineView

from ..log import get_logger

logger = get_logger(__name__)

EDITOR_HTML = Path(__file__).parent / "editor.html"


class _EditorPage(QWebEnginePage):
    """Página web que reenvía los mensajes de consola JS al logger de Python."""

    def javaScriptConsoleMessage(self, level, message, lineNumber, sourceID) -> None:
        msg = f"JS ({sourceID}:{lineNumber}): {message}"
        if level == QWebEnginePage.JavaScriptConsoleMessageLevel.ErrorMessageLevel:
            logger.error(msg)
        elif level == QWebEnginePage.JavaScriptConsoleMessageLevel.WarningMessageLevel:
            logger.warning(msg)
        else:
            logger.debug(msg)


class EditorView(QWebEngineView):
    """Vista web que avisa del clic derecho en lugar de mostrar el menú de Chromium.

    contextMenuEvent llega después de que la página haya procesado el clic
    (el JS ya sabe sobre qué palabra se pulsó), a diferencia del modo
    CustomContextMenu de Qt, que lo intercepta antes.
    """

    menu_pedido = Signal(QPoint)

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.cargado = False  # hasta que carga editor.html no hay funciones JS que llamar
        self.setPage(_EditorPage(self))

    def cargar_editor(self) -> None:
        self.load(QUrl.fromLocalFile(str(EDITOR_HTML)))

    def contextMenuEvent(self, event) -> None:
        self.menu_pedido.emit(event.pos())

    def js(self, codigo: str) -> None:
        # Antes de cargar se omite: al cargar, la ventana vuelve a aplicar la vista y el tema.
        if self.cargado:
            self.page().runJavaScript(codigo)

    def js_valor(self, codigo: str, callback) -> None:
        """Evalúa codigo tal cual (sin JSON.stringify ni esperar a la carga): el documento entero (F3.3)."""
        self.page().runJavaScript(codigo, callback)

    def js_json(self, expresion: str, callback) -> None:
        """Evalúa expresion en la página y pasa el resultado a callback.

        El valor viaja como texto JSON: Qt no siempre convierte bien objetos
        y booleanos de JavaScript a Python, pero los textos sí.
        """
        self.page().runJavaScript(
            f"JSON.stringify({expresion})",
            lambda texto: callback(json.loads(texto) if texto else None),
        )
