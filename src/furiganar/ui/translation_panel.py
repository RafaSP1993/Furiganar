"""Translation panel: the translated paragraphs, read-only, with their progress."""

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QGuiApplication, QTextBlockFormat, QTextCursor
from PySide6.QtWidgets import QDockWidget, QHBoxLayout, QLabel, QPushButton, QTextEdit, QVBoxLayout, QWidget

from ..texts import format_number, t

PARAGRAPH_GAP = 8
# A line break inside a paragraph, for Qt.
LINE_SEPARATOR = "\u2028"


class TranslationPanel(QDockWidget):
    copy_requested = Signal()
    cancel_requested = Signal()

    def __init__(self, parent) -> None:
        super().__init__(parent)
        self.setObjectName("translation_panel")
        self.setAllowedAreas(Qt.DockWidgetArea.LeftDockWidgetArea | Qt.DockWidgetArea.RightDockWidgetArea)
        box = QWidget()
        layout = QVBoxLayout(box)

        self.status_label = QLabel()
        self.status_label.setWordWrap(True)
        layout.addWidget(self.status_label)

        self.outdated_label = QLabel()
        self.outdated_label.setWordWrap(True)
        self.outdated_label.hide()
        layout.addWidget(self.outdated_label)

        self.text = QTextEdit()
        self.text.setReadOnly(True)
        self.text.setTextInteractionFlags(
            Qt.TextInteractionFlag.TextSelectableByMouse | Qt.TextInteractionFlag.TextSelectableByKeyboard
        )
        layout.addWidget(self.text, 1)

        buttons = QHBoxLayout()
        self.cancel_button = QPushButton()
        self.cancel_button.clicked.connect(self.cancel_requested)
        self.copy_button = QPushButton()
        self.copy_button.clicked.connect(self.copy_requested)
        for button in (self.cancel_button, self.copy_button):
            button.setFocusPolicy(Qt.FocusPolicy.NoFocus)
            buttons.addWidget(button)
        layout.addLayout(buttons)

        self.note = QLabel()
        self.note.setWordWrap(True)
        layout.addWidget(self.note)
        self.setWidget(box)
        self._language = ""
        self._done = self._total = 0
        self.clear()
        self.retranslate()

    def retranslate(self) -> None:
        """Set the panel texts in the current language (on creation and on language change)."""
        self.setWindowTitle(t("panel.traduccion"))
        self.outdated_label.setText(t("traduccion.desactualizada"))
        self.cancel_button.setText(t("traduccion.cancelar"))
        self.copy_button.setText(t("traduccion.copiar"))
        self.copy_button.setToolTip(t("pista.copiar_traduccion"))
        self.note.setText(t("traduccion.nota"))
        self._show_progress()

    def _show_progress(self) -> None:
        if not self._language:
            self.status_label.setText(t("traduccion.vacia"))
            return
        self.status_label.setText(
            t(f"traduccion.progreso.{self._language}", n=format_number(self._done), total=format_number(self._total))
        )

    def start(self, language: str, total: int) -> None:
        self.clear()
        self._language, self._total = language, total
        self._show_progress()
        self.cancel_button.show()
        self.show()
        self.raise_()

    def add_paragraph(self, text: str) -> None:
        """Add a paragraph at the end. The selection and the scroll position do not move."""
        cursor = QTextCursor(self.text.document())
        cursor.movePosition(QTextCursor.MoveOperation.End)
        paragraph = QTextBlockFormat()
        paragraph.setBottomMargin(PARAGRAPH_GAP)
        if self._done:
            cursor.insertBlock(paragraph)
        else:
            cursor.setBlockFormat(paragraph)
        cursor.insertText(text.replace("\n", LINE_SEPARATOR))
        self._done += 1
        self._show_progress()
        self.copy_button.setEnabled(True)

    def finish(self) -> None:
        self.cancel_button.hide()

    def mark_outdated(self) -> None:
        self.outdated_label.show()

    def clear(self) -> None:
        self.text.clear()
        self._language, self._done, self._total = "", 0, 0
        self.outdated_label.hide()
        self.cancel_button.hide()
        self.copy_button.setEnabled(False)
        self._show_progress()

    def copy_text(self, text: str) -> None:
        QGuiApplication.clipboard().setText(text)
