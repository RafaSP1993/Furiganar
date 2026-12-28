"""Editor view: ``editor.html`` in a ``QWebEngineView``, with its bridge."""

from pathlib import Path

from PySide6.QtCore import QFile, QIODevice, QPoint, QTimer, QUrl, Signal
from PySide6.QtWebChannel import QWebChannel
from PySide6.QtWebEngineCore import QWebEngineLoadingInfo, QWebEnginePage, QWebEngineScript
from PySide6.QtWebEngineWidgets import QWebEngineView

from ..log import get_logger
from .bridge import EditorBridge

logger = get_logger(__name__)

EDITOR_HTML_PATH_PATH = Path(__file__).parent / "editor.html"
QWEBCHANNEL_JS_URL = "qrc:///qtwebchannel/qwebchannel.js"
WATCHDOG_MS = 5000


def _is_editor(url: QUrl) -> bool:
    """Return whether the address is the editor page."""
    return url.isLocalFile() and Path(url.toLocalFile()).resolve() == EDITOR_HTML_PATH_PATH.resolve()


class _EditorPage(QWebEnginePage):
    """Web page that never leaves the editor and sends the JS console messages to the log."""

    def acceptNavigationRequest(self, url, navigation_type, is_main_frame) -> bool:
        """Return True only for ``editor.html``, so that links and dropped files do not replace the editor."""
        if _is_editor(url):
            return True
        logger.warning("Blocked navigation away from the editor: %s", url.toString()[:200])
        return False

    def createWindow(self, window_type):
        """Return None, so that links cannot open windows."""
        return None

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
    """Return the script that loads ``qwebchannel.js`` before the editor code."""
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
    """Web view of the editor. It sends a signal on a right click and does not show the Chromium menu."""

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
        # Only a load of the editor itself restarts the bridge. A blocked navigation (a link, a dropped file) also
        # starts a load, but the page stays: disconnecting then would leave the bridge waiting forever.
        self.page().loadingChanged.connect(self._on_loading_changed)
        self.loadFinished.connect(self._on_load_finished)
        self._watchdog = QTimer(self)
        self._watchdog.setSingleShot(True)
        self._watchdog.setInterval(WATCHDOG_MS)
        self._watchdog.timeout.connect(self._warn_if_not_connected)

    def load_editor(self) -> None:
        self.load(QUrl.fromLocalFile(str(EDITOR_HTML_PATH_PATH)))

    def contextMenuEvent(self, event) -> None:
        self.menu_requested.emit(event.pos())

    def _on_loading_changed(self, info: QWebEngineLoadingInfo) -> None:
        if info.status() == QWebEngineLoadingInfo.LoadStatus.LoadStartedStatus and _is_editor(info.url()):
            self._on_load_started()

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
