"""Panel «Navegación» (Fase 6g): el esquema del documento con sus títulos.

Como el panel del análisis gramatical, solo es la interfaz: avisa con señales y
MainWindow hace el trabajo (pedir el esquema al editor y llevar el cursor al
título). Salen los párrafos con los estilos Título 1 y Título 2, en árbol.
Desde la 6j sus textos salen de `t()`; `retraducir()` los vuelve a poner al cambiar de idioma (RF-43).
"""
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

from ..textos import t


class PanelNavegacion(QDockWidget):
    ir_a = Signal(int, str)  # línea del título en el editor y su texto
    actualizar = Signal()

    def __init__(self, parent) -> None:
        super().__init__(t("panel.navegacion"), parent)
        self.setObjectName("panel_navegacion")
        self.setAllowedAreas(Qt.DockWidgetArea.LeftDockWidgetArea | Qt.DockWidgetArea.RightDockWidgetArea)
        caja = QWidget()
        lista = QVBoxLayout(caja)

        self.arbol = QTreeWidget()
        self.arbol.setHeaderHidden(True)
        self.arbol.setColumnCount(1)
        self.arbol.setFocusPolicy(Qt.FocusPolicy.NoFocus)  # el foco sigue en el texto
        # Un clic basta, como en Word (itemActivated pide doble clic en algunos sistemas).
        self.arbol.itemClicked.connect(self._pulsado)
        lista.addWidget(self.arbol, 1)

        self.vacio = QLabel()
        self.vacio.setWordWrap(True)
        self.vacio.setEnabled(False)  # en gris: es una nota
        lista.addWidget(self.vacio)

        self.boton_actualizar = QPushButton()
        self.boton_actualizar.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.boton_actualizar.clicked.connect(self.actualizar)
        lista.addWidget(self.boton_actualizar)

        self.nota = QLabel()
        self.nota.setWordWrap(True)
        self.nota.setEnabled(False)
        lista.addWidget(self.nota)
        self.setWidget(caja)
        self._ultimo: list[dict] | None = None
        self.retraducir()
        self.poner([])

    def retraducir(self) -> None:
        """Los textos del panel en el idioma actual (al crearlo y al cambiar de idioma)."""
        self.setWindowTitle(t("panel.navegacion"))
        self.arbol.setToolTip(t("pista.arbol_navegacion"))
        self.vacio.setText(t("navegacion.vacio"))
        self.boton_actualizar.setText(t("navegacion.actualizar"))
        self.boton_actualizar.setToolTip(t("pista.actualizar_navegacion"))
        self.nota.setText(t("navegacion.nota"))

    def poner(self, titulos: list[dict]) -> None:
        """Rehace el árbol con [{nivel, texto, linea}], salvo que no haya cambiado nada."""
        if titulos == self._ultimo:
            return
        self._ultimo = titulos
        self.arbol.clear()
        padre = None
        for titulo in titulos:
            item = QTreeWidgetItem([titulo["texto"]])
            item.setData(0, Qt.ItemDataRole.UserRole, (int(titulo["linea"]), titulo["texto"]))
            item.setToolTip(0, titulo["texto"])
            if titulo["nivel"] == 1 or padre is None:
                self.arbol.addTopLevelItem(item)
                if titulo["nivel"] == 1:
                    padre = item
            else:
                padre.addChild(item)
        self.arbol.expandAll()
        self.vacio.setVisible(not titulos)

    def titulos(self) -> list[str]:
        """Los textos del árbol, en orden (para las pruebas)."""
        out = []

        def recorrer(item, nivel):
            out.append("  " * nivel + item.text(0))
            for i in range(item.childCount()):
                recorrer(item.child(i), nivel + 1)

        for i in range(self.arbol.topLevelItemCount()):
            recorrer(self.arbol.topLevelItem(i), 0)
        return out

    def _pulsado(self, item, _columna) -> None:
        datos = item.data(0, Qt.ItemDataRole.UserRole)
        if datos:
            linea, texto = datos
            self.ir_a.emit(linea, texto)
