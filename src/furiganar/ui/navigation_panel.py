"""Navigation panel: the outline of the document."""

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QDockWidget,
    QLabel,
    QPushButton,
    QTreeWidget,
    QTreeWidgetItem,
    QVBoxLayout,
    QWidget,
)

from ..texts import t


class NavigationPanel(QDockWidget):
    """The panel with the headings of the document. A click on one goes to it."""

    go_to = Signal(int, str)
    refresh_requested = Signal()

    def __init__(self, parent) -> None:
        super().__init__(t("panel.navegacion"), parent)
        self.setObjectName("navigation_panel")
        self.setAllowedAreas(Qt.DockWidgetArea.LeftDockWidgetArea | Qt.DockWidgetArea.RightDockWidgetArea)
        box = QWidget()
        layout = QVBoxLayout(box)

        self.tree = QTreeWidget()
        self.tree.setHeaderHidden(True)
        self.tree.setColumnCount(1)
        self.tree.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.tree.itemClicked.connect(self._on_clicked)
        layout.addWidget(self.tree, 1)

        self.empty_label = QLabel()
        self.empty_label.setWordWrap(True)
        self.empty_label.setEnabled(False)
        layout.addWidget(self.empty_label)

        self.refresh_button = QPushButton()
        self.refresh_button.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.refresh_button.clicked.connect(self.refresh_requested)
        layout.addWidget(self.refresh_button)

        self.note = QLabel()
        self.note.setWordWrap(True)
        self.note.setEnabled(False)
        layout.addWidget(self.note)
        self.setWidget(box)
        self._last: list[dict] | None = None
        self.retranslate()
        self.set_headings([])

    def retranslate(self) -> None:
        """Set the panel texts in the current language."""
        self.setWindowTitle(t("panel.navegacion"))
        self.tree.setToolTip(t("pista.arbol_navegacion"))
        self.empty_label.setText(t("navegacion.vacio"))
        self.refresh_button.setText(t("navegacion.actualizar"))
        self.refresh_button.setToolTip(t("pista.actualizar_navegacion"))
        self.note.setText(t("navegacion.nota"))

    def set_headings(self, headings: list[dict]) -> None:
        """Rebuild the tree from ``[{nivel, texto, linea}]``, only if the headings changed."""
        if headings == self._last:
            return
        self._last = headings
        self.tree.clear()
        parent = None
        for heading in headings:
            item = QTreeWidgetItem([heading["texto"]])
            item.setData(0, Qt.ItemDataRole.UserRole, (int(heading["linea"]), heading["texto"]))
            item.setToolTip(0, heading["texto"])
            if heading["nivel"] == 1 or parent is None:
                self.tree.addTopLevelItem(item)
                if heading["nivel"] == 1:
                    parent = item
            else:
                parent.addChild(item)
        self.tree.expandAll()
        self.empty_label.setVisible(not headings)

    def headings(self) -> list[str]:
        """Return the texts of the tree in order, for the tests."""
        out = []

        def walk(item, level):
            out.append("  " * level + item.text(0))
            for index in range(item.childCount()):
                walk(item.child(index), level + 1)

        for index in range(self.tree.topLevelItemCount()):
            walk(self.tree.topLevelItem(index), 0)
        return out

    def _on_clicked(self, item, _column) -> None:
        data = item.data(0, Qt.ItemDataRole.UserRole)
        if data:
            line, text = data
            self.go_to.emit(line, text)
