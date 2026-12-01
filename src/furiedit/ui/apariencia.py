"""El tema (claro, sepia, oscuro o según el sistema; RF-31) y el modo concentración (F11 y Esc; RF-35).

Sale de `main_window.py` en F3.4: solo pinta la ventana y el editor. Cada función recibe la ventana y usa sus
nombres de siempre (`tema`, `view`, `ajustes`, `barra_formato`, `panel_analisis`, `find_bar`…) y, para el editor,
su puente (`_editor`, 6i.3).
"""
from typing import TYPE_CHECKING

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor
from PySide6.QtWidgets import QApplication

from ..textos import t

if TYPE_CHECKING:
    from .main_window import MainWindow

# Fondo de la vista mientras carga la página (el mismo --fondo del CSS): sin destello blanco.
FONDOS = {"claro": "#eeece7", "sepia": "#e8dfcc", "oscuro": "#1b1b1d"}


def aplicar_tema(v: "MainWindow") -> None:
    """Aplica el tema al editor (CSS) y a la ventana Qt, y lo recuerda.

    Sepia usa la ventana clara. «Según el sistema» deja que Qt siga al
    sistema y elige claro u oscuro para el editor.
    """
    E = Qt.ColorScheme
    hints = QApplication.styleHints()
    esquema = {"claro": E.Light, "sepia": E.Light, "oscuro": E.Dark}.get(v.tema, E.Unknown)
    hints.setColorScheme(esquema)
    if v.tema in FONDOS:
        css = v.tema
    else:
        css = "oscuro" if hints.colorScheme() == E.Dark else "claro"
    v.view.page().setBackgroundColor(QColor(FONDOS[css]))
    v._editor.aplicar_tema(css)
    v.ajustes.setValue("vista/tema", v.tema)


def modo_concentracion(v: "MainWindow", activo: bool) -> None:
    """Pantalla completa sin menús ni barras: solo el texto (F11 / Esc)."""
    v.acc_salir_concentracion.setEnabled(activo)
    if activo:
        v._geometria_previa = v.saveGeometry()
        v._estaba_maximizada = v.isMaximized()
        v.menuBar().hide()
        v.barra_formato.hide()
        v.statusBar().hide()
        v._panel_estaba_abierto = v.panel_analisis.isVisible()
        v.panel_analisis.hide()
        v.find_bar.hide()
        v.showFullScreen()
        v._editor.aviso_temporal(t("aviso.salir_concentracion"))
    else:
        v.menuBar().show()
        v.barra_formato.show()
        v.statusBar().show()
        if getattr(v, "_panel_estaba_abierto", False):
            v.panel_analisis.show()
        if v._estaba_maximizada:
            v.showMaximized()
        else:
            v.showNormal()
        v._geometria_previa = None
    v.view.setFocus()
