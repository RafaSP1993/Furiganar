"""Barra de buscar y reemplazar (abajo de la ventana).

Desde la 6i.3 busca por el puente del editor (`adaptadores.EditorPuente`: `buscar`, `reemplazar` y
`reemplazar_todo`), sin armar JS en cadenas. Desde la 6j, sus textos salen de `t()` y `retraducir()` los vuelve a
poner al cambiar de idioma (RF-43).
"""
from typing import TYPE_CHECKING

from PySide6.QtWidgets import QCheckBox, QLabel, QLineEdit, QPushButton, QToolBar, QWidget

from ..textos import t

if TYPE_CHECKING:
    from .adaptadores import EditorPuente


class FindBar(QToolBar):
    def __init__(self, parent: QWidget, editor: "EditorPuente") -> None:
        super().__init__(t("barra.buscar"), parent)
        self._editor = editor
        self.setMovable(False)

        self.buscar = QLineEdit()
        self.reemplazo = QLineEdit()
        self._resultado: tuple[str, dict[str, object]] | None = None  # lo que dice `estado`, para retraducirlo
        self.estado = QLabel("")
        self.buscar.returnPressed.connect(self.siguiente)
        self.reemplazo.returnPressed.connect(self.reemplazar)

        self.addWidget(self.buscar)
        for texto, funcion in (("▲", self.anterior), ("▼", self.siguiente)):
            boton = QPushButton(texto)
            boton.setFixedWidth(32)
            boton.clicked.connect(funcion)
            self.addWidget(boton)
        self.addSeparator()
        self.addWidget(self.reemplazo)
        self.botones: list[tuple[QPushButton, str]] = []
        for clave, funcion in (
            ("buscar.reemplazar", self.reemplazar),
            ("buscar.reemplazar_todo", self.reemplazar_todo),
        ):
            boton = QPushButton()
            boton.clicked.connect(funcion)
            self.addWidget(boton)
            self.botones.append((boton, clave))
        self.addSeparator()
        # Como en Word japonés (Fase 6f): Ａ = A, ｶﾞ = ガ, か = カ. La regla está
        # en conversion.tablas_busqueda (con tests); el editor la aplica.
        self.ignorar_ancho = QCheckBox()
        self.ignorar_kana = QCheckBox()
        for casilla in (self.ignorar_ancho, self.ignorar_kana):
            self.addWidget(casilla)
        self.addSeparator()
        self.addWidget(self.estado)
        self.cerrar = QPushButton("✕")
        self.cerrar.setFixedWidth(32)
        self.cerrar.clicked.connect(self.hide)
        self.addWidget(self.cerrar)
        self.retraducir()
        self.hide()

    def retraducir(self) -> None:
        """Los textos de la barra en el idioma actual (al crearla y al cambiar de idioma)."""
        self.setWindowTitle(t("barra.buscar"))
        self.buscar.setPlaceholderText(t("buscar.buscar"))
        self.reemplazo.setPlaceholderText(t("buscar.reemplazar_por"))
        for boton, clave in self.botones:
            boton.setText(t(clave))
        self.ignorar_ancho.setText(t("buscar.ignorar_ancho"))
        self.ignorar_ancho.setToolTip(t("pista.ignorar_ancho"))
        self.ignorar_kana.setText(t("buscar.ignorar_kana"))
        self.ignorar_kana.setToolTip(t("pista.ignorar_kana"))
        self.cerrar.setToolTip(t("pista.cerrar_busqueda"))
        if self._resultado:
            clave, valores = self._resultado
            self.estado.setText(t(clave, **valores))

    def _poner_estado(self, clave: str | None, **valores: object) -> None:
        self._resultado = (clave, valores) if clave else None
        self.estado.setText(t(clave, **valores) if clave else "")

    def mostrar(self, con_reemplazo: bool, texto_inicial: str = "") -> None:
        if texto_inicial and "\n" not in texto_inicial:
            self.buscar.setText(texto_inicial)
        self.show()
        campo = self.reemplazo if con_reemplazo and self.buscar.text() else self.buscar
        campo.setFocus()
        campo.selectAll()

    def keyPressEvent(self, event) -> None:
        from PySide6.QtCore import Qt

        if event.key() == Qt.Key.Key_Escape:
            self.hide()
        else:
            super().keyPressEvent(event)

    # ---------- acciones ----------

    def _opciones(self) -> dict[str, bool]:
        return {"ancho": self.ignorar_ancho.isChecked(), "kana": self.ignorar_kana.isChecked()}

    def _texto(self) -> str | None:
        texto = self.buscar.text()
        if not texto:
            self._poner_estado(None)
            self.buscar.setFocus()
            return None
        return texto

    def _mostrar_resultado(self, r) -> None:
        if not r or not r["total"]:
            self._poner_estado("buscar.sin_resultados")
        else:
            self._poner_estado("buscar.x_de_y", x=r["indice"], y=r["total"])

    def siguiente(self) -> None:
        if texto := self._texto():
            self._editor.buscar(texto, False, self._opciones(), self._mostrar_resultado)

    def anterior(self) -> None:
        if texto := self._texto():
            self._editor.buscar(texto, True, self._opciones(), self._mostrar_resultado)

    def reemplazar(self) -> None:
        if texto := self._texto():
            self._editor.reemplazar(texto, self.reemplazo.text(), self._opciones(), self._mostrar_resultado)

    def reemplazar_todo(self) -> None:
        if texto := self._texto():
            self._editor.reemplazar_todo(
                texto, self.reemplazo.text(), self._opciones(),
                lambda n: self._poner_estado("buscar.reemplazos", n=n or 0),
            )
