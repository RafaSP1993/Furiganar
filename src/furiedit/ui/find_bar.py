"""Barra de buscar y reemplazar (abajo de la ventana).

Desde la 6i.3 busca por el puente del editor (`adaptadores.EditorPuente`: `buscar`, `reemplazar` y
`reemplazar_todo`), sin armar JS en cadenas.
"""
from typing import TYPE_CHECKING

from PySide6.QtWidgets import QCheckBox, QLabel, QLineEdit, QPushButton, QToolBar, QWidget

if TYPE_CHECKING:
    from .adaptadores import EditorPuente


class FindBar(QToolBar):
    def __init__(self, parent: QWidget, editor: "EditorPuente") -> None:
        super().__init__("Buscar y reemplazar", parent)
        self._editor = editor
        self.setMovable(False)

        self.buscar = QLineEdit(placeholderText="Buscar")
        self.reemplazo = QLineEdit(placeholderText="Reemplazar por")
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
        for texto, funcion in (("Reemplazar", self.reemplazar), ("Reemplazar todo", self.reemplazar_todo)):
            boton = QPushButton(texto)
            boton.clicked.connect(funcion)
            self.addWidget(boton)
        self.addSeparator()
        # Como en Word japonés (Fase 6f): Ａ = A, ｶﾞ = ガ, か = カ. La regla está
        # en conversion.tablas_busqueda (con tests); el editor la aplica.
        self.ignorar_ancho = QCheckBox("Ignorar 全角/半角")
        self.ignorar_ancho.setToolTip("Ignorar ancho completo/medio: Ａ = A, １ = 1, ｶﾞ = ガ")
        self.ignorar_kana = QCheckBox("Ignorar ひらがな/カタカナ")
        self.ignorar_kana.setToolTip("Ignorar hiragana/katakana: か = カ")
        for casilla in (self.ignorar_ancho, self.ignorar_kana):
            self.addWidget(casilla)
        self.addSeparator()
        self.addWidget(self.estado)
        cerrar = QPushButton("✕")
        cerrar.setFixedWidth(32)
        cerrar.setToolTip("Cerrar (Esc)")
        cerrar.clicked.connect(self.hide)
        self.addWidget(cerrar)
        self.hide()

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
            self.estado.setText("")
            self.buscar.setFocus()
            return None
        return texto

    def _mostrar_resultado(self, r) -> None:
        if not r or not r["total"]:
            self.estado.setText("Sin resultados")
        else:
            self.estado.setText(f"{r['indice']} de {r['total']}")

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
                lambda n: self.estado.setText(f"{n or 0} reemplazos"),
            )
