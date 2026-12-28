"""The theme (light, sepia, dark or system) and focus mode."""

from typing import TYPE_CHECKING

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor
from PySide6.QtWidgets import QApplication

from ..texts import t
from . import actions

if TYPE_CHECKING:
    from .main_window import MainWindow

BACKGROUNDS = {"claro": "#eeece7", "sepia": "#e8dfcc", "oscuro": "#1b1b1d"}


def css_theme(window: "MainWindow") -> str:
    """Return the theme in use: the chosen one, or the one that matches the system."""
    if window.theme in BACKGROUNDS:
        return window.theme
    return "oscuro" if QApplication.styleHints().colorScheme() == Qt.ColorScheme.Dark else "claro"


def apply_theme(window: "MainWindow") -> None:
    """Apply the theme to the editor and the window, and store it in the settings."""
    scheme = Qt.ColorScheme
    hints = QApplication.styleHints()
    outline = {"claro": scheme.Light, "sepia": scheme.Light, "oscuro": scheme.Dark}.get(
        window.theme, scheme.Unknown
    )
    hints.setColorScheme(outline)
    theme = css_theme(window)
    window.view.page().setBackgroundColor(QColor(BACKGROUNDS[theme]))
    window._editor.apply_theme(theme)
    window.settings.setValue("vista/tema", window.theme)
    actions.refresh_paragraph_icons(window)


def concentration_mode(window: "MainWindow", active: bool) -> None:
    """Enter or leave focus mode: full screen without menus or bars (F11, or Esc to leave)."""
    window.action_exit_focus.setEnabled(active)
    if active:
        window._previous_geometry = window.saveGeometry()
        window._estaba_maximizada = window.isMaximized()
        window.menuBar().hide()
        window.format_toolbar.hide()
        window.paragraph_toolbar.hide()
        window.statusBar().hide()
        window._open_panels = [
            panel for panel in (window.analysis_panel, window.translation_panel) if not panel.isHidden()
        ]
        for panel in window._open_panels:
            panel.hide()
        window.find_bar.hide()
        window.showFullScreen()
        window._editor.temporary_notice(t("aviso.salir_concentracion"))
    else:
        window.menuBar().show()
        window.format_toolbar.show()
        window.paragraph_toolbar.show()
        window.statusBar().show()
        for panel in getattr(window, "_open_panels", []):
            panel.show()
        if window._estaba_maximizada:
            window.showMaximized()
        else:
            window.showNormal()
        window._previous_geometry = None
    window.view.setFocus()
