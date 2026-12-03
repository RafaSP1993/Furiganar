"""Icons: the app icon and the ones painted with QPainter (including the Japanese font combo)."""

from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QFont, QFontDatabase, QIcon, QPainter, QPixmap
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


def japanese_fonts(combo: QComboBox, inherited: str) -> None:
    """Fill the combo with installed Japanese fonts."""
    combo.addItem(inherited, "")
    for family in QFontDatabase.families(QFontDatabase.WritingSystem.Japanese):
        if family.startswith("@"):
            continue
        combo.addItem(family, family)
        combo.setItemData(combo.count() - 1, QFont(family), Qt.ItemDataRole.FontRole)
