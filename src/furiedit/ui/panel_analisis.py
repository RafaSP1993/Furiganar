"""Panel «Análisis gramatical» (Fase 6d): botones, casillas por categoría y opciones.

Solo es la interfaz: avisa con señales y MainWindow hace el trabajo (pedir el
texto al editor, analizar con gramatica.py y pintar con CSS.highlights).
Desde la 6j sus textos salen de `t()`; `retraducir()` los vuelve a poner al cambiar de idioma (RF-43).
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
from ..textos import t
from .iconos import icono_color

MODOS = [("fondo", "analisis.modo_fondo"), ("subrayado", "analisis.modo_subrayado")]


class PanelAnalisis(QDockWidget):
    analizar = Signal()
    borrar = Signal()
    categorias_cambiadas = Signal(list)  # claves de las categorías que se ven
    modo_cambiado = Signal(str)  # "fondo" o "subrayado"
    terminaciones_cambiadas = Signal(bool)

    def __init__(self, parent, visibles: list[str], modo: str, terminaciones: bool) -> None:
        super().__init__(t("panel.analisis"), parent)
        self.setObjectName("panel_analisis")
        self.setAllowedAreas(Qt.DockWidgetArea.LeftDockWidgetArea | Qt.DockWidgetArea.RightDockWidgetArea)
        caja = QWidget()
        lista = QVBoxLayout(caja)

        botones = QHBoxLayout()
        self.boton_analizar = QPushButton()
        self.boton_analizar.clicked.connect(self.analizar)
        self.boton_borrar = QPushButton()
        self.boton_borrar.clicked.connect(self.borrar)
        for b in (self.boton_analizar, self.boton_borrar):
            b.setFocusPolicy(Qt.FocusPolicy.NoFocus)  # el foco sigue en el texto
            botones.addWidget(b)
        lista.addLayout(botones)

        # Una casilla por categoría, con su color y cuántas palabras hay.
        self.casillas: dict[str, QCheckBox] = {}
        rejilla = QGridLayout()
        for fila, (clave, _nombre, color, _oscuro) in enumerate(CATEGORIAS):
            casilla = QCheckBox()
            casilla.setIcon(icono_color(color))
            casilla.setChecked(clave in visibles)
            casilla.setFocusPolicy(Qt.FocusPolicy.NoFocus)
            casilla.toggled.connect(lambda _v: self.categorias_cambiadas.emit(self.visibles()))
            rejilla.addWidget(casilla, fila, 0)
            self.casillas[clave] = casilla
        lista.addLayout(rejilla)

        todas = QHBoxLayout()
        self.botones_todas: list[tuple[QPushButton, str]] = []
        for clave, marcar in (("analisis.todas", True), ("analisis.ninguna", False)):
            b = QPushButton()
            self.botones_todas.append((b, clave))
            b.setFocusPolicy(Qt.FocusPolicy.NoFocus)
            b.clicked.connect(lambda _=False, m=marcar: self._marcar_todas(m))
            todas.addWidget(b)
        lista.addLayout(todas)

        self.casilla_terminaciones = QCheckBox()
        self.casilla_terminaciones.setChecked(terminaciones)
        self.casilla_terminaciones.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.casilla_terminaciones.toggled.connect(self.terminaciones_cambiadas)
        lista.addWidget(self.casilla_terminaciones)

        self.combo_modo = QComboBox()
        for clave, texto in MODOS:
            self.combo_modo.addItem(t(texto), clave)
        self.combo_modo.setCurrentIndex(max(0, self.combo_modo.findData(modo)))
        self.combo_modo.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.combo_modo.activated.connect(lambda _i: self.modo_cambiado.emit(self.modo()))
        lista.addWidget(self.combo_modo)

        self.nota = QLabel()
        self.nota.setWordWrap(True)
        self.nota.setEnabled(False)  # en gris: es una nota, no una opción
        lista.addWidget(self.nota)
        lista.addStretch(1)
        self.setWidget(caja)
        self._recuento: dict[str, int] | None = None
        self._motivo: str | None = None  # por qué está desactivado (lo dice la nota)
        self.retraducir()

    def retraducir(self) -> None:
        """Los textos del panel en el idioma actual (al crearlo y al cambiar de idioma)."""
        self.setWindowTitle(t("panel.analisis"))
        self.boton_analizar.setText(t("analisis.analizar"))
        self.boton_analizar.setToolTip(t("pista.analizar"))
        self.boton_borrar.setText(t("analisis.borrar"))
        self.boton_borrar.setToolTip(t("pista.borrar_analisis"))
        for b, clave in self.botones_todas:
            b.setText(t(clave))
        self.casilla_terminaciones.setText(t("analisis.terminaciones"))
        self.casilla_terminaciones.setToolTip(t("pista.terminaciones"))
        for i, (_clave, texto) in enumerate(MODOS):
            self.combo_modo.setItemText(i, t(texto))
        self.combo_modo.setToolTip(t("pista.modo_analisis"))
        self.nota.setText(self._motivo or t("analisis.nota"))
        self.poner_recuento(self._recuento)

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
        self._recuento = recuento
        for clave, casilla in self.casillas.items():
            n = (recuento or {}).get(clave)
            nombre = t(f"categoria.{clave}")
            casilla.setText(nombre if n is None else f"{nombre} ({n})")
        self.boton_borrar.setEnabled(recuento is not None)

    def desactivar(self, motivo: str) -> None:
        """Sin CSS.highlights en el motor: el panel se ve pero no se puede usar."""
        self.widget().setEnabled(False)
        self._motivo = motivo
        self.nota.setText(motivo)
