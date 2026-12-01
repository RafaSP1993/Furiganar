"""La vista del editor: `editor.html` en un `QWebEngineView`, con su puente `QWebChannel` (6i.3, ADR-22).

Sale de `main_window.py` en F3.4. `EDITOR_HTML` es el único sitio con la ruta del editor (H-33). Desde la 6i.3,
Python habla con el editor solo por el puente (`ui/puente.py`): ya no hay `runJavaScript()` ni avisos por el
título. La vista está **cargada** (`cargado`, señal `editor_listo`) cuando la página ha terminado de cargar
(`loadFinished`) y el editor ha conectado con el canal: entonces la ventana le aplica la vista, el tema y los datos.
"""
from pathlib import Path

from PySide6.QtCore import QFile, QIODevice, QPoint, QTimer, QUrl, Signal
from PySide6.QtWebChannel import QWebChannel
from PySide6.QtWebEngineCore import QWebEnginePage, QWebEngineScript
from PySide6.QtWebEngineWidgets import QWebEngineView

from ..log import get_logger
from .puente import EditorBridge

logger = get_logger(__name__)

# El build del editor (frontend/, `npm run build`; ADR-24): un solo HTML con todo dentro.
EDITOR_HTML = Path(__file__).parent / "editor.html"
QWEBCHANNEL_JS = "qrc:///qtwebchannel/qwebchannel.js"  # viene con Qt (módulo QtWebChannel)
# Si el editor no conecta con el canal en este tiempo tras cargar, algo falla: se apunta en el registro.
VIGIA_MS = 5000


class _EditorPage(QWebEnginePage):
    """Página web que reenvía los mensajes de consola JS al logger de Python."""

    def triggerAction(self, action, checked=False) -> None:
        # Editar → Deshacer y Rehacer: el historial es el del editor (ProseMirror, 6i.4), no el de Chromium, así que
        # van por el puente; el resto de las acciones (cortar, copiar, pegar…), como siempre.
        vista = self.parent()
        W = QWebEnginePage.WebAction
        if action in (W.Undo, W.Redo) and isinstance(vista, EditorView):
            vista.puente.llamar("deshacer" if action == W.Undo else "rehacer")
            return
        super().triggerAction(action, checked)

    def javaScriptConsoleMessage(self, level, message, lineNumber, sourceID) -> None:
        msg = f"JS ({sourceID}:{lineNumber}): {message}"
        if level == QWebEnginePage.JavaScriptConsoleMessageLevel.ErrorMessageLevel:
            logger.error(msg)
        elif level == QWebEnginePage.JavaScriptConsoleMessageLevel.WarningMessageLevel:
            logger.warning(msg)
        else:
            logger.debug(msg)


def _script_qwebchannel() -> QWebEngineScript:
    """`qwebchannel.js`, inyectado al crear el documento (antes del script del editor).

    Se inyecta desde Python y no con un `<script src="qrc:…">` en `editor.html`: así la página, que es un `file://`,
    no pide un recurso `qrc:`, y en Chrome (las pruebas, sin Qt) no hay un script que falle al cargar.
    """
    script = QWebEngineScript()
    script.setName("qwebchannel.js")
    archivo = QFile(":/qtwebchannel/qwebchannel.js")
    if archivo.open(QIODevice.OpenModeFlag.ReadOnly):
        script.setSourceCode(bytes(archivo.readAll().data()).decode("utf-8"))
        archivo.close()
    else:  # sin el recurso a mano, que lo lea QtWebEngine (admite qrc:)
        logger.warning("No se pudo leer qwebchannel.js de los recursos de Qt; se pasa su dirección.")
        script.setSourceUrl(QUrl(QWEBCHANNEL_JS))
    script.setInjectionPoint(QWebEngineScript.InjectionPoint.DocumentCreation)
    script.setWorldId(QWebEngineScript.ScriptWorldId.MainWorld)
    script.setRunsOnSubFrames(False)
    return script


class EditorView(QWebEngineView):
    """Vista web con el puente del editor, que avisa del clic derecho en lugar de mostrar el menú de Chromium.

    contextMenuEvent llega después de que la página haya procesado el clic
    (el JS ya sabe sobre qué palabra se pulsó), a diferencia del modo
    CustomContextMenu de Qt, que lo intercepta antes.
    """

    menu_pedido = Signal(QPoint)
    editor_listo = Signal()  # la página ha cargado y el editor ha conectado con el puente

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.cargado = False  # hasta que carga editor.html y conecta el puente no hay a quién llamar
        self._pagina_cargada = False
        self.setPage(_EditorPage(self))
        # El puente (ADR-22): el objeto `puente` del canal, en el mundo principal de la página.
        self.puente = EditorBridge(self)
        self._canal = QWebChannel(self)
        self._canal.registerObject("puente", self.puente)
        self.page().setWebChannel(self._canal)
        self.page().scripts().insert(_script_qwebchannel())
        self.puente.conectado.connect(self._comprobar_listo)
        self.loadStarted.connect(self._al_empezar_carga)
        self.loadFinished.connect(self._al_terminar_carga)
        # Un temporizador hijo de la vista (no un singleShot suelto): muere con ella.
        self._vigia = QTimer(self)
        self._vigia.setSingleShot(True)
        self._vigia.setInterval(VIGIA_MS)
        self._vigia.timeout.connect(self._avisar_si_no_conecta)

    def cargar_editor(self) -> None:
        self.load(QUrl.fromLocalFile(str(EDITOR_HTML)))

    def contextMenuEvent(self, event) -> None:
        self.menu_pedido.emit(event.pos())

    def _al_empezar_carga(self) -> None:
        self.cargado = False
        self._pagina_cargada = False
        self.puente.desconectar()

    def _al_terminar_carga(self, _ok: bool) -> None:
        self._pagina_cargada = True
        self._vigia.start()
        self._comprobar_listo()

    def _comprobar_listo(self) -> None:
        if self.cargado or not (self._pagina_cargada and self.puente.esta_listo):
            return
        self._vigia.stop()
        self.cargado = True
        self.editor_listo.emit()

    def _avisar_si_no_conecta(self) -> None:
        if not self.puente.esta_listo:
            logger.error("El editor no ha conectado con Python por el QWebChannel en %d ms.", VIGIA_MS)
