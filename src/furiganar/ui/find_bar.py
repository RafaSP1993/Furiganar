"""Find and replace bar, at the bottom of the window."""

from typing import TYPE_CHECKING

from PySide6.QtWidgets import QCheckBox, QLabel, QLineEdit, QPushButton, QToolBar, QWidget

from ..texts import t

if TYPE_CHECKING:
    from .adapters import EditorAdapter


class FindBar(QToolBar):
    """The bar that finds and replaces text in the editor."""

    def __init__(self, parent: QWidget, editor: "EditorAdapter") -> None:
        super().__init__(t("barra.buscar"), parent)
        self._editor = editor
        self.setMovable(False)

        self.search_input = QLineEdit()
        self.replace_input = QLineEdit()
        self._result: tuple[str, dict[str, object]] | None = None
        self.status = QLabel("")
        self.search_input.returnPressed.connect(self.next_match)
        self.replace_input.returnPressed.connect(self.replace)

        self.addWidget(self.search_input)
        for text, function in (("▲", self.previous_match), ("▼", self.next_match)):
            button = QPushButton(text)
            button.setFixedWidth(32)
            button.clicked.connect(function)
            self.addWidget(button)
        self.addSeparator()
        self.addWidget(self.replace_input)
        self.buttons: list[tuple[QPushButton, str]] = []
        for key, function in (
            ("buscar.reemplazar", self.replace),
            ("buscar.reemplazar_todo", self.replace_all),
        ):
            button = QPushButton()
            button.clicked.connect(function)
            self.addWidget(button)
            self.buttons.append((button, key))
        self.addSeparator()
        self.ignore_width = QCheckBox()
        self.ignore_kana = QCheckBox()
        for checkbox in (self.ignore_width, self.ignore_kana):
            self.addWidget(checkbox)
        self.addSeparator()
        self.addWidget(self.status)
        self.close_button = QPushButton("✕")
        self.close_button.setFixedWidth(32)
        self.close_button.clicked.connect(self.hide)
        self.addWidget(self.close_button)
        self.retranslate()
        self.hide()

    def retranslate(self) -> None:
        """Set the bar texts in the current language."""
        self.setWindowTitle(t("barra.buscar"))
        self.search_input.setPlaceholderText(t("buscar.buscar"))
        self.replace_input.setPlaceholderText(t("buscar.reemplazar_por"))
        for button, key in self.buttons:
            button.setText(t(key))
        self.ignore_width.setText(t("buscar.ignorar_ancho"))
        self.ignore_width.setToolTip(t("pista.ignorar_ancho"))
        self.ignore_kana.setText(t("buscar.ignorar_kana"))
        self.ignore_kana.setToolTip(t("pista.ignorar_kana"))
        self.close_button.setToolTip(t("pista.cerrar_busqueda"))
        if self._result:
            key, values = self._result
            self.status.setText(t(key, **values))

    def _set_status(self, key: str | None, **values: object) -> None:
        self._result = (key, values) if key else None
        self.status.setText(t(key, **values) if key else "")

    def show_bar(self, with_replace: bool, initial_text: str = "") -> None:
        if initial_text and "\n" not in initial_text:
            self.search_input.setText(initial_text)
        self.show()
        field = self.replace_input if with_replace and self.search_input.text() else self.search_input
        field.setFocus()
        field.selectAll()

    def keyPressEvent(self, event) -> None:
        from PySide6.QtCore import Qt

        if event.key() == Qt.Key.Key_Escape:
            self.hide()
        else:
            super().keyPressEvent(event)


    def _options(self) -> dict[str, bool]:
        return {"ancho": self.ignore_width.isChecked(), "kana": self.ignore_kana.isChecked()}

    def _text(self) -> str | None:
        text = self.search_input.text()
        if not text:
            self._set_status(None)
            self.search_input.setFocus()
            return None
        return text

    def _show_result(self, result) -> None:
        if not result or not result["total"]:
            self._set_status("buscar.sin_resultados")
        else:
            self._set_status("buscar.x_de_y", x=result["indice"], y=result["total"])

    def next_match(self) -> None:
        if text := self._text():
            self._editor.find(text, False, self._options(), self._show_result)

    def previous_match(self) -> None:
        if text := self._text():
            self._editor.find(text, True, self._options(), self._show_result)

    def replace(self) -> None:
        if text := self._text():
            self._editor.replace(text, self.replace_input.text(), self._options(), self._show_result)

    def replace_all(self) -> None:
        if text := self._text():
            self._editor.replace_all(
                text, self.replace_input.text(), self._options(),
                lambda count: self._set_status("buscar.reemplazos", n=count or 0),
            )
