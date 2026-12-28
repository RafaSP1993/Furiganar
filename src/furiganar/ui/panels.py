"""Panels of the window: grammar analysis and translation on the right, navigation on the left."""

from typing import TYPE_CHECKING

from PySide6.QtCore import Qt

from .. import grammar
from . import actions
from .analysis_panel import AnalysisPanel
from .navigation_panel import NavigationPanel
from .translation_panel import TranslationPanel

if TYPE_CHECKING:
    from .main_window import MainWindow


def is_open(panel) -> bool:
    """Return whether the panel is open, also behind another tab."""
    return not panel.isHidden()


def build_analysis_panel(window: "MainWindow") -> None:
    """Create the grammar analysis panel, closed, on the right."""
    visible = window.settings.value("analisis/visibles", grammar.CATEGORY_KEYS)
    visible = [visible] if isinstance(visible, str) else list(visible or [])
    window.analysis_panel = AnalysisPanel(
        window,
        visible,
        str(window.settings.value("analisis/modo", "fondo")),
        window.settings.value("analisis/endings", True, type=bool),
    )
    window.addDockWidget(Qt.DockWidgetArea.RightDockWidgetArea, window.analysis_panel)
    window.analysis_panel.hide()
    panel = window.analysis_panel
    panel.analyze_requested.connect(window.analyze_grammar)
    panel.clear_requested.connect(window.clear_analysis)
    panel.categories_changed.connect(window._analysis_categories)
    panel.mode_changed.connect(window._on_analysis_mode)
    panel.endings_changed.connect(window._on_endings)

    window.action_analysis = panel.toggleViewAction()
    actions.label_analysis_action(window, window.action_analysis)
    window.action_analysis.toggled.connect(window._analysis.on_analysis_panel_opened)


def build_translation_panel(window: "MainWindow") -> None:
    """Create the translation panel, closed, in a tab next to the analysis panel."""
    window.translation_panel = TranslationPanel(window)
    window.addDockWidget(Qt.DockWidgetArea.RightDockWidgetArea, window.translation_panel)
    window.tabifyDockWidget(window.analysis_panel, window.translation_panel)
    window.translation_panel.hide()
    window.translation_panel.copy_requested.connect(window.copy_translation)
    window.translation_panel.cancel_requested.connect(window.cancel_translation)
    window.action_translation = window.translation_panel.toggleViewAction()
    window.action_translation.triggered.connect(lambda opened: opened and window.translation_panel.raise_())
    window.labels.text(window.action_translation, "accion.panel_traduccion")
    window.labels.tooltip(window.action_translation, "pista.panel_traduccion")


def build_navigation_panel(window: "MainWindow") -> None:
    """Create the navigation panel, closed, on the left."""
    window.navigation_panel = NavigationPanel(window)
    window.addDockWidget(Qt.DockWidgetArea.LeftDockWidgetArea, window.navigation_panel)
    window.navigation_panel.hide()
    window.navigation_panel.go_to.connect(window.go_to_heading)
    window.navigation_panel.refresh_requested.connect(window.update_outline)
    window.action_navigation = window.navigation_panel.toggleViewAction()
    actions.label_navigation_action(window, window.action_navigation)
    window.action_navigation.toggled.connect(window._analysis.on_navigation_panel_opened)
