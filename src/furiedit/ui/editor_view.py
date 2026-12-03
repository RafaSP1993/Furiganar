"""Editor view: ``editor.html`` in a ``QWebEngineView`` with its ``QWebChannel`` bridge."""

from pathlib import Path

from PySide6.QtCore import QFile, QIODevice, QPoint, QTimer, QUrl, Signal
from PySide6.QtWebChannel import QWebChannel
from PySide6.QtWebEngineCore import QWebEnginePage, QWebEngineScript
from PySide6.QtWebEngineWidgets import QWebEngineView

from ..log import get_logger
from .bridge import EditorBridge

logger = get_logger(__name__)

EDITOR_HTML_PATH_PATH = Path(__file__).parent / "editor.html"
QWEBCHANNEL_JS_URL = "qrc:///qtwebchannel/qwebchannel.js"
WATCHDOG_MS = 5000


class _EditorPage(QWebEnginePage):
    """Web page that forwards JS console messages to the Python logger."""

    def triggerAction(self, action, checked=False) -> None:
        view = self.parent()
        web_action = QWebEnginePage.WebAction
        if action in (web_action.Undo, web_action.Redo) and isinstance(view, EditorView):
            view.bridge.call("deshacer" if action == web_action.Undo else "rehacer")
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


def _qwebchannel_script() -> QWebEngineScript:
    """Return ``qwebchannel.js``, injected at document creation (before the editor script)."""
    script = QWebEngineScript()
    script.setName("qwebchannel.js")
    file = QFile(":/qtwebchannel/qwebchannel.js")
    if file.open(QIODevice.OpenModeFlag.ReadOnly):
        script.setSourceCode(bytes(file.readAll().data()).decode("utf-8"))
        file.close()
    else:
        logger.warning("Could not read qwebchannel.js from Qt resources; passing its URL instead.")
        script.setSourceUrl(QUrl(QWEBCHANNEL_JS_URL))
    script.setInjectionPoint(QWebEngineScript.InjectionPoint.DocumentCreation)
    script.setWorldId(QWebEngineScript.ScriptWorldId.MainWorld)
    script.setRunsOnSubFrames(False)
    return script


class EditorView(QWebEngineView):
    """Web view with the editor bridge, reporting right-clicks instead of showing Chromium's menu."""

    menu_requested = Signal(QPoint)
    editor_ready = Signal()

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.loaded = False
        self._page_loaded = False
        self.setPage(_EditorPage(self))
        self.bridge = EditorBridge(self)
        self._channel = QWebChannel(self)
        self._channel.registerObject("puente", self.bridge)
        self.page().setWebChannel(self._channel)
        self.page().scripts().insert(_qwebchannel_script())
        self.bridge.connected.connect(self._check_ready)
        self.loadStarted.connect(self._on_load_started)
        self.loadFinished.connect(self._on_load_finished)
        self._watchdog = QTimer(self)
        self._watchdog.setSingleShot(True)
        self._watchdog.setInterval(WATCHDOG_MS)
        self._watchdog.timeout.connect(self._warn_if_not_connected)

    def load_editor(self) -> None:
        self.load(QUrl.fromLocalFile(str(EDITOR_HTML_PATH_PATH)))

    def contextMenuEvent(self, event) -> None:
        self.menu_requested.emit(event.pos())

    def _on_load_started(self) -> None:
        self.loaded = False
        self._page_loaded = False
        self.bridge.disconnect()

    def _on_load_finished(self, _ok: bool) -> None:
        self._page_loaded = True
        self._watchdog.start()
        self._check_ready()

    def _check_ready(self) -> None:
        if self.loaded or not (self._page_loaded and self.bridge.is_ready):
            return
        self._watchdog.stop()
        self.loaded = True
        self.editor_ready.emit()

    def _warn_if_not_connected(self) -> None:
        if not self.bridge.is_ready:
            logger.error("The editor did not connect to Python over QWebChannel within %d ms.", WATCHDOG_MS)
