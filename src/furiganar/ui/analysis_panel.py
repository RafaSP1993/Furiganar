"""Grammar analysis panel: buttons, a checkbox for each category, and options."""

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDockWidget,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from ..grammar import CATEGORIES
from ..texts import t
from .icons import color_icon

MODES = [("fondo", "analisis.modo_fondo"), ("subrayado", "analisis.modo_subrayado")]


class AnalysisPanel(QDockWidget):
    """The grammar analysis panel. Its signals tell the presenter what the user changes."""

    analyze_requested = Signal()
    clear_requested = Signal()
    categories_changed = Signal(list)
    mode_changed = Signal(str)
    endings_changed = Signal(bool)

    def __init__(self, parent, visible: list[str], mode: str, endings: bool) -> None:
        super().__init__(t("panel.analisis"), parent)
        self.setObjectName("analysis_panel")
        self.setAllowedAreas(Qt.DockWidgetArea.LeftDockWidgetArea | Qt.DockWidgetArea.RightDockWidgetArea)
        box = QWidget()
        layout = QVBoxLayout(box)

        buttons = QHBoxLayout()
        self.analyze_button = QPushButton()
        self.analyze_button.clicked.connect(self.analyze_requested)
        self.clear_button = QPushButton()
        self.clear_button.clicked.connect(self.clear_requested)
        for button in (self.analyze_button, self.clear_button):
            button.setFocusPolicy(Qt.FocusPolicy.NoFocus)
            buttons.addWidget(button)
        layout.addLayout(buttons)

        self.checkboxes: dict[str, QCheckBox] = {}
        grid = QGridLayout()
        for row, (key, _name, color, _dark) in enumerate(CATEGORIES):
            checkbox = QCheckBox()
            checkbox.setIcon(color_icon(color))
            checkbox.setChecked(key in visible)
            checkbox.setFocusPolicy(Qt.FocusPolicy.NoFocus)
            checkbox.toggled.connect(lambda _checked: self.categories_changed.emit(self.visible_categories()))
            grid.addWidget(checkbox, row, 0)
            self.checkboxes[key] = checkbox
        layout.addLayout(grid)

        all_row = QHBoxLayout()
        self.all_buttons: list[tuple[QPushButton, str]] = []
        for key, check in (("analisis.todas", True), ("analisis.ninguna", False)):
            button = QPushButton()
            self.all_buttons.append((button, key))
            button.setFocusPolicy(Qt.FocusPolicy.NoFocus)
            button.clicked.connect(lambda _checked=False, value=check: self._set_all(value))
            all_row.addWidget(button)
        layout.addLayout(all_row)

        self.endings_checkbox = QCheckBox()
        self.endings_checkbox.setChecked(endings)
        self.endings_checkbox.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.endings_checkbox.toggled.connect(self.endings_changed)
        layout.addWidget(self.endings_checkbox)

        self.mode_combo = QComboBox()
        for key, text in MODES:
            self.mode_combo.addItem(t(text), key)
        self.mode_combo.setCurrentIndex(max(0, self.mode_combo.findData(mode)))
        self.mode_combo.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.mode_combo.activated.connect(lambda _index: self.mode_changed.emit(self.mode()))
        layout.addWidget(self.mode_combo)

        self.note = QLabel()
        self.note.setWordWrap(True)
        self.note.setEnabled(False)
        layout.addWidget(self.note)
        layout.addStretch(1)
        self.setWidget(box)
        self._count: dict[str, int] | None = None
        self._reason: str | None = None
        self.retranslate()

    def retranslate(self) -> None:
        """Set the panel texts in the current language."""
        self.setWindowTitle(t("panel.analisis"))
        self.analyze_button.setText(t("analisis.analizar"))
        self.analyze_button.setToolTip(t("pista.analizar"))
        self.clear_button.setText(t("analisis.borrar"))
        self.clear_button.setToolTip(t("pista.clear_analysis"))
        for button, key in self.all_buttons:
            button.setText(t(key))
        self.endings_checkbox.setText(t("analisis.endings"))
        self.endings_checkbox.setToolTip(t("pista.endings"))
        for index, (_key, text) in enumerate(MODES):
            self.mode_combo.setItemText(index, t(text))
        self.mode_combo.setToolTip(t("pista.analysis_mode"))
        self.note.setText(self._reason or t("analisis.nota"))
        self.set_count(self._count)

    def visible_categories(self) -> list[str]:
        return [key for key, checkbox in self.checkboxes.items() if checkbox.isChecked()]

    def mode(self) -> str:
        return self.mode_combo.currentData()

    def endings(self) -> bool:
        return self.endings_checkbox.isChecked()

    def _set_all(self, check: bool) -> None:
        for checkbox in self.checkboxes.values():
            checkbox.blockSignals(True)
            checkbox.setChecked(check)
            checkbox.blockSignals(False)
        self.categories_changed.emit(self.visible_categories())

    def set_count(self, count: dict[str, int] | None) -> None:
        """Show "Verb (12)" in each category, or only the name without an analysis."""
        self._count = count
        for key, checkbox in self.checkboxes.items():
            number = (count or {}).get(key)
            name = t(f"categoria.{key}")
            checkbox.setText(name if number is None else f"{name} ({number})")
        self.clear_button.setEnabled(count is not None)

    def disable(self, reason: str) -> None:
        """Disable the panel and show the reason."""
        self.widget().setEnabled(False)
        self._reason = reason
        self.note.setText(reason)
