"""Los dos paneles de la ventana: Análisis gramatical (a la derecha, RF-38) y Navegación (a la izquierda, RF-37).

Sale de `main_window.py` en F3.4: solo los crea, los coloca y los conecta; lo que hacen lo decide
`AnalysisPresenter` (ADR-20). Como en `actions.py`, cada función recibe la ventana y le deja los paneles y sus
acciones con los nombres de siempre (`panel_analisis`, `acc_analisis`, `panel_navegacion`, `acc_navegacion`; H-27).
"""
from typing import TYPE_CHECKING

from PySide6.QtCore import Qt

from .. import gramatica
from . import actions
from .panel_analisis import PanelAnalisis
from .panel_navegacion import PanelNavegacion

if TYPE_CHECKING:
    from .main_window import MainWindow


def abierto(panel) -> bool:
    """¿Está abierto el panel (el usuario no lo ha cerrado)?

    No sirve isVisible(): da False si la ventana no se ve (minimizada, o en la
    prueba de Qt, que la abre sin pintarla), y el panel sigue abierto.
    isHidden() solo mira si al panel lo han ocultado (cerrado, o el modo
    concentración)."""
    return not panel.isHidden()


def construir_panel_analisis(v: "MainWindow") -> None:
    """Panel a la derecha, cerrado al empezar (Ver → Análisis gramatical)."""
    visibles = v.ajustes.value("analisis/visibles", gramatica.CLAVES)
    visibles = [visibles] if isinstance(visibles, str) else list(visibles or [])  # QSettings y listas de 1
    v.panel_analisis = PanelAnalisis(
        v,
        visibles,
        str(v.ajustes.value("analisis/modo", "fondo")),
        v.ajustes.value("analisis/terminaciones", True, type=bool),
    )
    v.addDockWidget(Qt.DockWidgetArea.RightDockWidgetArea, v.panel_analisis)
    v.panel_analisis.hide()
    p = v.panel_analisis
    p.analizar.connect(v.analizar_gramatica)
    p.borrar.connect(v.borrar_analisis)
    p.categorias_cambiadas.connect(v._categorias_analisis)
    p.modo_cambiado.connect(v._modo_analisis)
    p.terminaciones_cambiadas.connect(v._terminaciones_analisis)

    v.acc_analisis = p.toggleViewAction()
    actions.rotular_accion_analisis(v, v.acc_analisis)
    # Al abrir el panel se analiza, si no hay análisis: es lo que se espera ver.
    v.acc_analisis.toggled.connect(v._analisis.al_abrir_panel_analisis)


def construir_panel_navegacion(v: "MainWindow") -> None:
    """Panel a la izquierda, cerrado al empezar (Ver → Panel de navegación)."""
    v.panel_navegacion = PanelNavegacion(v)
    v.addDockWidget(Qt.DockWidgetArea.LeftDockWidgetArea, v.panel_navegacion)
    v.panel_navegacion.hide()
    v.panel_navegacion.ir_a.connect(v.ir_a_titulo)
    v.panel_navegacion.actualizar.connect(v.actualizar_esquema)
    v.acc_navegacion = v.panel_navegacion.toggleViewAction()
    actions.rotular_accion_navegacion(v, v.acc_navegacion)
    v.acc_navegacion.toggled.connect(v._analisis.al_abrir_panel_navegacion)
