"""The list of readings that opens below a word, with the colors of the editor page."""

from typing import TYPE_CHECKING

from PySide6.QtCore import QEvent, QEventLoop, QPoint, QRectF, QSize, Qt
from PySide6.QtGui import (
    QColor,
    QFont,
    QIcon,
    QInputMethodEvent,
    QKeyEvent,
    QPainter,
    QPaintEvent,
    QPalette,
    QPen,
    QPixmap,
)
from PySide6.QtWidgets import QAbstractButton, QLineEdit, QVBoxLayout, QWidget

from ..texts import t
from .appearance import css_theme

if TYPE_CHECKING:
    from .main_window import MainWindow

# Paper, ink, soft ink, highlight and border: the first three are the ones of editor.css.
COLORS = {
    "claro": ("#fcfbf8", "#1f1f1f", "#5f5f5f", "#14000000", "#d5d2cb"),
    "sepia": ("#f6eedc", "#3b2f22", "#6b5a45", "#1f5a3b1a", "#d6c8a8"),
    "oscuro": ("#242427", "#e6e3dc", "#a9a59c", "#24ffffff", "#47474c"),
}
READING_FONTS = ["BIZ UDMincho Medium", "BIZ UDMincho", "Yu Mincho", "Noto Serif JP", "Noto Serif CJK JP"]
ROW_HEIGHT, MIN_WIDTH = 34, 220
LEFT, RIGHT, PADDING = 36, 36, 6
RULE = 11
GAP = 4
_MIDDLE = Qt.AlignmentFlag.AlignVCenter
_CENTER = Qt.AlignmentFlag.AlignCenter


def _reading_font() -> QFont:
    font = QFont(READING_FONTS)
    font.setPixelSize(20)
    return font


class _Row:
    """What the rows of the list share: colors, highlight and the sign on the left."""

    menu: "ReadingMenu"

    def paint_row(self, painter: QPainter, sign: str) -> None:
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        if self.menu.highlighted() is self:
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(self.menu.highlight)
            painter.drawRoundedRect(self.rect(), 5, 5)
        painter.setFont(self.menu.small)
        painter.setPen(self.menu.soft)
        painter.drawText(0, 0, 32, self.height(), _CENTER, sign)


class ReadingOption(_Row, QAbstractButton):
    """A row with one reading."""

    def __init__(self, menu: "ReadingMenu", reading: str, number: int, current: bool) -> None:
        super().__init__(menu)
        self.menu, self.number = menu, number
        self.setText(reading)
        self.setFont(_reading_font())
        self.setCheckable(True)
        self.setChecked(current)
        self.setAttribute(Qt.WidgetAttribute.WA_Hover)
        self.clicked.connect(lambda: menu.finish(reading))

    def sizeHint(self) -> QSize:
        return QSize(LEFT + self.fontMetrics().horizontalAdvance(self.text()) + RIGHT, ROW_HEIGHT)

    def paintEvent(self, _event: QPaintEvent) -> None:
        painter = QPainter(self)
        self.paint_row(painter, str(self.number))
        if self.isChecked():
            painter.drawText(self.rect().adjusted(0, 0, -14, 0), _MIDDLE | Qt.AlignmentFlag.AlignRight, "✓")
        painter.setFont(self.font())
        painter.setPen(self.menu.ink)
        painter.drawText(self.rect().adjusted(LEFT, 0, 0, 0), _MIDDLE, self.text())
        painter.end()


class ReadingBox(_Row, QLineEdit):
    """The last row, where the user types another reading."""

    def __init__(self, menu: "ReadingMenu") -> None:
        super().__init__(menu)
        self.menu = menu
        self._composing = False
        self.setAccessibleName(t("lista.otra_lectura"))
        self.setFont(_reading_font())
        self.setFrame(False)
        self.setFixedHeight(ROW_HEIGHT)
        self.setTextMargins(LEFT - 2, 0, 0, 0)
        self.setContextMenuPolicy(Qt.ContextMenuPolicy.NoContextMenu)
        self.setStyleSheet(f"QLineEdit {{ background: transparent; border: none; color: {menu.ink.name()}; }}")
        accept = self.addAction(_enter_icon(menu.soft), QLineEdit.ActionPosition.TrailingPosition)
        accept.setVisible(False)
        accept.triggered.connect(self.accept)
        self.textChanged.connect(lambda text: accept.setVisible(bool(text.strip())))

    def accept(self) -> None:
        """Choose the typed reading. An empty box does nothing."""
        reading = self.text().strip()
        if reading:
            self.menu.finish(reading)

    def inputMethodEvent(self, event: QInputMethodEvent) -> None:
        """Hide the hint while the IME composes."""
        self._composing = bool(event.preeditString())
        super().inputMethodEvent(event)
        self.update()

    def paintEvent(self, event: QPaintEvent) -> None:
        painter = QPainter(self)
        self.paint_row(painter, "✎")
        if not self.text() and not self._composing:
            painter.drawText(self.rect().adjusted(LEFT, 0, 0, 0), _MIDDLE, t("lista.otra_lectura"))
        painter.end()
        super().paintEvent(event)


def _enter_icon(color: QColor) -> QIcon:
    """Return the Enter arrow of the box. It appears when there is a typed reading."""
    pixmap = QPixmap(32, 32)
    pixmap.setDevicePixelRatio(2)
    pixmap.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    painter.setPen(QPen(color, 1.4))
    painter.drawPolyline([QPoint(13, 4), QPoint(13, 10), QPoint(3, 10)])
    painter.drawPolyline([QPoint(6, 7), QPoint(3, 10), QPoint(6, 13)])
    painter.end()
    return QIcon(pixmap)


class ReadingMenu(QWidget):
    """Numbered readings, with a mark on the current one, and a box to type another.

    It is a window and not a popup, because the IME does not type in a popup."""

    def __init__(self, parent, readings: list[str], current: str, theme: str) -> None:
        flags = Qt.WindowType
        super().__init__(parent, flags.Tool | flags.FramelessWindowHint | flags.NoDropShadowWindowHint)
        self.paper, self.ink, self.soft, self.highlight, self.border = map(QColor, COLORS[theme])
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        # With an explicit family: a painter would take the one of the row, which is Mincho.
        self.small = QFont(self.font().families())
        self.small.setPixelSize(13)
        self.chosen: str | None = None
        self._loop = QEventLoop(self)
        self.options = [
            ReadingOption(self, reading, number, reading == current) for number, reading in enumerate(readings, 1)
        ]
        self.box = ReadingBox(self)
        palette = self.box.palette()
        palette.setColor(QPalette.ColorRole.Highlight, self.soft)
        palette.setColor(QPalette.ColorRole.HighlightedText, self.paper)
        self.box.setPalette(palette)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(PADDING, PADDING, PADDING, PADDING)
        layout.setSpacing(0)
        for option in self.options:
            layout.addWidget(option)
        layout.addSpacing(RULE)
        layout.addWidget(self.box)
        self.setMinimumWidth(MIN_WIDTH)
        self.adjustSize()
        (self.options[0] if self.options else self.box).setFocus()

    def highlighted(self) -> QWidget | None:
        """Return the reading under the mouse or, without one, the row with the focus."""
        return next((option for option in self.options if option.underMouse()), self.focusWidget())

    def choose(self) -> str | None:
        """Show the list and wait. Return the reading, or None if the user closes the list."""
        self.show()
        self.activateWindow()
        self._loop.exec()
        return self.chosen

    def finish(self, reading: str | None) -> None:
        """Close the list with this result. Only the first call counts."""
        if self._loop.isRunning():
            self.chosen = reading
            self._loop.quit()

    def event(self, event: QEvent) -> bool:
        """Close the list when the user goes to another window."""
        if event.type() in (QEvent.Type.WindowDeactivate, QEvent.Type.Close):
            self.finish(None)
        elif event.type() in (QEvent.Type.HoverMove, QEvent.Type.Enter, QEvent.Type.Leave):
            self._repaint_rows()
        return super().event(event)

    def focusNextPrevChild(self, forward: bool) -> bool:
        moved = super().focusNextPrevChild(forward)
        self._repaint_rows()
        return moved

    def _repaint_rows(self) -> None:
        for row in (*self.options, self.box):
            row.update()

    def keyPressEvent(self, event: QKeyEvent) -> None:
        """Move with the arrows, choose with Enter or a number, and close with Esc."""
        key, typed = event.key(), event.text()
        focused = self.focusWidget()
        if key == Qt.Key.Key_Escape:
            self.finish(None)
        elif key in (Qt.Key.Key_Return, Qt.Key.Key_Enter):
            if focused is self.box:
                self.box.accept()
            elif isinstance(focused, ReadingOption):
                focused.click()
        elif key in (Qt.Key.Key_Down, Qt.Key.Key_Up):
            self.focusNextPrevChild(key == Qt.Key.Key_Down)
        elif focused is not self.box and typed.isdecimal() and 1 <= int(typed) <= len(self.options):
            self.options[int(typed) - 1].click()

    def paintEvent(self, _event: QPaintEvent) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setPen(QPen(self.border, 1))
        painter.setBrush(self.paper)
        painter.drawRoundedRect(QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5), 8, 8)
        if self.options:
            left = PADDING + 10
            painter.fillRect(left, self.box.y() - RULE // 2 - 1, self.width() - 2 * left, 1, self.border)
        painter.end()


def _place(window: "MainWindow", menu: ReadingMenu, box: dict[str, float]) -> QPoint:
    """Return the position of the list: below the word or, without room, above it. It never leaves the screen."""
    view, zoom = window.view, window.view.zoomFactor()
    x = min(max(0, round(box["x"] * zoom)), view.width())
    bottom = min(max(0, round((box["y"] + box["alto"]) * zoom) + GAP), view.height())
    point = view.mapToGlobal(QPoint(x, bottom))
    screen = window.screen().availableGeometry()
    if point.y() + menu.height() > screen.bottom():
        # Half a word more, to leave the furigana in sight.
        point.setY(point.y() - round(box["alto"] * zoom * 1.5) - 2 * GAP - menu.height())
    return QPoint(
        max(screen.left(), min(point.x(), screen.right() - menu.width())),
        max(screen.top(), min(point.y(), screen.bottom() - menu.height())),
    )


def choose_reading(window: "MainWindow", readings: list[str], current: str, box: dict[str, float]) -> str | None:
    """List readings next to the word. Return the chosen or typed one, or None if the user closes the list."""
    menu = ReadingMenu(window, readings, current, css_theme(window))
    menu.move(_place(window, menu, box))
    reading = menu.choose()
    menu.hide()
    menu.deleteLater()
    window.view.setFocus()
    return reading
