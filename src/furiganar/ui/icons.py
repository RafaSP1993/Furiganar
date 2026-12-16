"""Icons: the app icon and the ones painted with QPainter (including the Japanese font combo)."""

from pathlib import Path

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QFont, QFontDatabase, QIcon, QPainter, QPen, QPixmap, QPolygonF
from PySide6.QtWidgets import QComboBox

ICON_PATH = Path(__file__).with_name("icon.ico")


def app_icon() -> QIcon:
    """Return the window and ``.exe`` icon: ``icon.ico`` next to this module."""
    return QIcon(str(ICON_PATH))


def color_icon(color: str) -> QIcon:
    """Return a small color square for menus and buttons: no packaged icon files needed."""
    pixmap = QPixmap(16, 16)
    pixmap.fill(QColor(color))
    painter = QPainter(pixmap)
    painter.setPen(QColor("#00000055"))
    painter.drawRect(0, 0, 15, 15)
    painter.end()
    return QIcon(pixmap)


def letter_icon(color: str, text: str) -> QIcon:
    """Return an "A" with a color bar underneath, like Word's color button."""
    pixmap = QPixmap(16, 16)
    pixmap.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pixmap)
    font = QFont()
    font.setBold(True)
    font.setPixelSize(11)
    painter.setFont(font)
    painter.setPen(QColor(text))
    painter.drawText(0, 0, 16, 12, Qt.AlignmentFlag.AlignCenter, "A")
    painter.fillRect(1, 12, 14, 4, QColor(color))
    painter.end()
    return QIcon(pixmap)


# Lines of the paragraph icons: (start, end) in a 16-unit box, one per text line (y = 3, 6, 9, 12).
_ALIGNMENT_LINES = {
    "izquierda": [(2, 14), (2, 10), (2, 14), (2, 8)],
    "centro": [(2, 14), (4, 12), (2, 14), (5, 11)],
    "derecha": [(2, 14), (6, 14), (2, 14), (8, 14)],
    "justificado": [(2, 14), (2, 14), (2, 14), (2, 14)],
}
PARAGRAPH_ICONS = (
    *_ALIGNMENT_LINES, "sangria_mas", "sangria_menos", "primera", "interlineado", "vinetas", "numeracion", "borde",
    "sombreado", "enlace", "imagen", "tabla",
)


def paragraph_icon(kind: str, color: QColor, vertical: bool = False) -> QIcon:
    """Return a paragraph tool icon painted in ``color``; in vertical text the lines turn into columns."""
    pixmap = QPixmap(32, 32)
    pixmap.setDevicePixelRatio(2)
    pixmap.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    if vertical:
        painter.translate(16, 0)
        painter.rotate(90)
    pen = QPen(color, 1.4)
    pen.setCapStyle(Qt.PenCapStyle.FlatCap)
    painter.setPen(pen)

    def line(x1: float, x2: float, y: float) -> None:
        painter.drawLine(QPointF(x1, y), QPointF(x2, y))

    def arrow(points: list[tuple[float, float]]) -> None:
        painter.setBrush(color)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.drawPolygon(QPolygonF([QPointF(x, y) for x, y in points]))
        painter.setPen(pen)

    if kind in _ALIGNMENT_LINES:
        for (x1, x2), y in zip(_ALIGNMENT_LINES[kind], (3, 6, 9, 12), strict=True):
            line(x1, x2, y)
    elif kind in ("sangria_mas", "sangria_menos"):
        for y in (3, 12):
            line(2, 14, y)
        for y in (6, 9):
            line(8, 14, y)
        arrow([(2, 5), (6, 7.5), (2, 10)] if kind == "sangria_mas" else [(6, 5), (2, 7.5), (6, 10)])
    elif kind == "primera":
        line(7, 14, 3)
        for y in (6, 9, 12):
            line(2, 14, y)
    elif kind == "interlineado":
        for y in (3, 8, 13):
            line(7, 14, y)
        painter.drawLine(QPointF(3.5, 4), QPointF(3.5, 12))
        arrow([(1.5, 4.5), (3.5, 1.5), (5.5, 4.5)])
        arrow([(1.5, 11.5), (3.5, 14.5), (5.5, 11.5)])
    elif kind == "vinetas":
        painter.setBrush(color)
        painter.setPen(Qt.PenStyle.NoPen)
        for y in (3.5, 8, 12.5):
            painter.drawEllipse(QPointF(3, y), 1.3, 1.3)
        painter.setPen(pen)
        for y in (3.5, 8, 12.5):
            line(6.5, 14, y)
    elif kind == "numeracion":
        font = QFont()
        font.setPixelSize(5)
        font.setBold(True)
        painter.setFont(font)
        for number, y in (("1", 3.5), ("2", 8), ("3", 12.5)):
            painter.drawText(QRectF(0, y - 3, 5, 6), Qt.AlignmentFlag.AlignCenter, number)
            line(6.5, 14, y)
    elif kind == "borde":
        painter.drawRect(QRectF(1.5, 1.5, 13, 13))
        for y in (5.5, 8, 10.5):
            line(4.5, 11.5, y)
    elif kind == "enlace":
        # Two links of a chain, at 45 degrees.
        painter.save()
        painter.translate(8, 8)
        painter.rotate(-45)
        painter.drawRoundedRect(QRectF(-7, -2.5, 7.5, 5), 2.5, 2.5)
        painter.drawRoundedRect(QRectF(-0.5, -2.5, 7.5, 5), 2.5, 2.5)
        painter.restore()
    elif kind == "imagen":
        # A picture: frame, a mountain and the sun (the window paints it without turning it).
        painter.drawRect(QRectF(1.5, 2.5, 13, 11))
        painter.setBrush(color)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.drawPolygon(QPolygonF([QPointF(2.5, 12.5), QPointF(6.5, 7), QPointF(9, 10), QPointF(10.5, 8.5),
                                       QPointF(13.5, 12.5)]))
        painter.drawEllipse(QPointF(11, 5.5), 1.4, 1.4)
        painter.setPen(pen)
    elif kind == "tabla":
        # A 3 × 3 grid (the window paints it without turning it).
        painter.drawRect(QRectF(1.5, 2.5, 13, 11))
        for x in (5.83, 10.17):
            painter.drawLine(QPointF(x, 2.5), QPointF(x, 13.5))
        for y in (6.17, 9.83):
            line(1.5, 14.5, y)
    elif kind == "sombreado":
        shade = QColor(color)
        shade.setAlphaF(0.35)
        painter.fillRect(QRectF(1, 1, 14, 14), shade)
        for y in (5, 8, 11):
            line(3.5, 12.5, y)
    painter.end()
    return QIcon(pixmap)


def japanese_fonts(combo: QComboBox, inherited: str) -> None:
    """Fill the combo with installed Japanese fonts."""
    combo.addItem(inherited, "")
    for family in QFontDatabase.families(QFontDatabase.WritingSystem.Japanese):
        if family.startswith("@"):
            continue
        combo.addItem(family, family)
        combo.setItemData(combo.count() - 1, QFont(family), Qt.ItemDataRole.FontRole)
