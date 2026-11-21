"""Panel «Análisis gramatical» (Fase 6d): botones, casillas por categoría y opciones.

Solo es la interfaz: avisa con señales y MainWindow hace el trabajo (pedir el
texto al editor, analizar con gramatica.py y pintar con CSS.highlights).
"""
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

from ..gramatica import CATEGORIAS
from .dialogos import icono_color

MODOS = [("fondo", "Fondo de color"), ("subrayado", "Subrayado de color")]


class PanelAnalisis(QDockWidget):
    analizar = Signal()
    borrar = Signal()
    categorias_cambiadas = Signal(list)  # claves de las categorías que se ven
    modo_cambiado = Signal(str)  # "fondo" o "subrayado"
    terminaciones_cambiadas = Signal(bool)

    def __init__(self, parent, visibles: list[str], modo: str, terminaciones: bool) -> None:
        super().__init__("Análisis gramatical", parent)
        self.setObjectName("panel_analisis")
        self.setAllowedAreas(Qt.DockWidgetArea.LeftDockWidgetArea | Qt.DockWidgetArea.RightDockWidgetArea)
        caja = QWidget()
        lista = QVBoxLayout(caja)

        botones = QHBoxLayout()
        self.boton_analizar = QPushButton("Analizar")
        self.boton_analizar.setToolTip("Colorear cada palabra según su categoría")
        self.boton_analizar.clicked.connect(self.analizar)
        self.boton_borrar = QPushButton("Borrar análisis")
        self.boton_borrar.setToolTip("Quitar los colores (el texto no cambia)")
        self.boton_borrar.clicked.connect(self.borrar)
        for b in (self.boton_analizar, self.boton_borrar):
            b.setFocusPolicy(Qt.FocusPolicy.NoFocus)  # el foco sigue en el texto
            botones.addWidget(b)
        lista.addLayout(botones)

        # Una casilla por categoría, con su color y cuántas palabras hay.
        self.casillas: dict[str, QCheckBox] = {}
        rejilla = QGridLayout()
        for fila, (clave, nombre, color, _oscuro) in enumerate(CATEGORIAS):
            casilla = QCheckBox(nombre)
            casilla.setIcon(icono_color(color))
            casilla.setChecked(clave in visibles)
            casilla.setFocusPolicy(Qt.FocusPolicy.NoFocus)
            casilla.toggled.connect(lambda _v: self.categorias_cambiadas.emit(self.visibles()))
            rejilla.addWidget(casilla, fila, 0)
            self.casillas[clave] = casilla
        lista.addLayout(rejilla)
        self.nombres = {clave: nombre for clave, nombre, *_ in CATEGORIAS}

        todas = QHBoxLayout()
        for texto, marcar in (("Todas", True), ("Ninguna", False)):
            b = QPushButton(texto)
            b.setFocusPolicy(Qt.FocusPolicy.NoFocus)
            b.clicked.connect(lambda _=False, m=marcar: self._marcar_todas(m))
            todas.addWidget(b)
        lista.addLayout(todas)

        self.casilla_terminaciones = QCheckBox("Incluir terminaciones")
        self.casilla_terminaciones.setToolTip(
            "Colorear 食べました o 高かった enteros con su palabra.\n"
            "Sin marcar, las terminaciones (ます, た…) salen como auxiliares."
        )
        self.casilla_terminaciones.setChecked(terminaciones)
        self.casilla_terminaciones.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.casilla_terminaciones.toggled.connect(self.terminaciones_cambiadas)
        lista.addWidget(self.casilla_terminaciones)

        self.combo_modo = QComboBox()
        for clave, texto in MODOS:
            self.combo_modo.addItem(texto, clave)
        self.combo_modo.setCurrentIndex(max(0, self.combo_modo.findData(modo)))
        self.combo_modo.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.combo_modo.setToolTip(
            "El subrayado no choca con los resaltados manuales.\n"
            "En texto vertical siempre se ve el fondo de color."
        )
        self.combo_modo.activated.connect(lambda _i: self.modo_cambiado.emit(self.modo()))
        lista.addWidget(self.combo_modo)

        self.nota = QLabel(
            "Análisis automático (MeCab): puede equivocarse con palabras raras. "
            "No se guarda ni sale en el PDF."
        )
        self.nota.setWordWrap(True)
        self.nota.setEnabled(False)  # en gris: es una nota, no una opción
        lista.addWidget(self.nota)
        lista.addStretch(1)
        self.setWidget(caja)
        self.poner_recuento(None)

    def visibles(self) -> list[str]:
        return [clave for clave, casilla in self.casillas.items() if casilla.isChecked()]

    def modo(self) -> str:
        return self.combo_modo.currentData()

    def terminaciones(self) -> bool:
        return self.casilla_terminaciones.isChecked()

    def _marcar_todas(self, marcar: bool) -> None:
        for casilla in self.casillas.values():
            casilla.blockSignals(True)
            casilla.setChecked(marcar)
            casilla.blockSignals(False)
        self.categorias_cambiadas.emit(self.visibles())

    def poner_recuento(self, recuento: dict[str, int] | None) -> None:
        """«Verbo (12)»; sin análisis, solo el nombre."""
        for clave, casilla in self.casillas.items():
            n = (recuento or {}).get(clave)
            casilla.setText(self.nombres[clave] if n is None else f"{self.nombres[clave]} ({n})")
        self.boton_borrar.setEnabled(recuento is not None)

    def desactivar(self, motivo: str) -> None:
        """Sin CSS.highlights en el motor: el panel se ve pero no se puede usar."""
        self.widget().setEnabled(False)
        self.nota.setText(motivo)
