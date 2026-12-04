"""The UI language in the view: labels that get re-applied and the Qt translation."""

from collections.abc import Callable
from typing import Any

from PySide6.QtCore import QLibraryInfo, QLocale, QSettings, QTranslator
from PySide6.QtWidgets import QApplication

from .. import texts
from ..log import get_logger

logger = get_logger(__name__)

SETTINGS_KEY = "interfaz/idioma"

_qt_translator: QTranslator | None = None


class Labels:
    """Functions that set the window's fixed texts; ``retranslate()`` calls them again."""

    def __init__(self) -> None:
        self._functions: list[Callable[[], None]] = []

    def add(self, function: Callable[[], None]) -> None:
        """Call ``function`` (which sets one or more texts with ``t()``) and keep it for the next language change."""
        function()
        self._functions.append(function)

    def text(self, control: Any, key: str, **values: object) -> None:
        self.add(lambda: control.setText(texts.t(key, **values)))

    def tooltip(self, control: Any, key: str, **values: object) -> None:
        self.add(lambda: control.setToolTip(texts.t(key, **values)))

    def title(self, control: Any, key: str) -> None:
        """Set a menu title (``setTitle``) or a bar/panel window title (``setWindowTitle``)."""
        setter = control.setTitle if hasattr(control, "setTitle") else control.setWindowTitle
        self.add(lambda: setter(texts.t(key)))

    def retranslate(self) -> None:
        """Re-apply every text in the current language. Controls Qt already deleted are forgotten."""
        alive = []
        for function in self._functions:
            try:
                function()
            except RuntimeError:
                continue
            alive.append(function)
        self._functions = alive


def install_qt_translation(code: str) -> None:
    """Switch Qt's own texts to language ``code``."""
    global _qt_translator
    app = QApplication.instance()
    if app is None:
        return
    if _qt_translator is not None:
        app.removeTranslator(_qt_translator)
        _qt_translator = None
    if code == "en":
        return
    translator = QTranslator(app)
    folder = QLibraryInfo.path(QLibraryInfo.LibraryPath.TranslationsPath)
    if translator.load(QLocale(code), "qtbase", "_", folder):
        app.installTranslator(translator)
        _qt_translator = translator
    else:
        logger.warning("Qt translation 'qtbase_%s' is missing from %s.", code, folder)


def initial_language(settings: QSettings) -> str:
    """Return the stored language or, the first time, Windows' (English if not one of the three), and store it."""
    stored = str(settings.value(SETTINGS_KEY, "") or "")
    if stored in texts.LANGUAGES:
        return stored
    code = texts.language_from_locale(QLocale.system().name())
    settings.setValue(SETTINGS_KEY, code)
    return code


def apply_initial_language(settings: QSettings) -> None:
    """At app startup (``main.py``), before creating the window."""
    code = initial_language(settings)
    texts.set_language(code)
    install_qt_translation(code)


def change_language(settings: QSettings, code: str) -> None:
    """View → Language: text table, Qt translation, and ``QSettings``. The window retranslates afterwards."""
    texts.set_language(code)
    settings.setValue(SETTINGS_KEY, code)
    install_qt_translation(code)
