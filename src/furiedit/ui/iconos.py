"""Iconos: los de la app y los que se pintan con QPainter (desplegable de fuentes japonesas incluido).

`icono_de_la_app` usa `icono.ico` (y `icono.png`), que están en esta misma carpeta: así la ruta funciona igual
desde el código y dentro del `.exe` (PyInstaller deja el paquete con sus datos; ADR-11, H-33). Los demás salen de
`dialogos.py` en F3.4 (H-31): los usan los diálogos, `actions.py` (menús y botones de resaltado y color) y el
panel de análisis, que antes importaba `dialogos` solo por `icono_color`.
"""

from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QFont, QFontDatabase, QIcon, QPainter, QPixmap
from PySide6.QtWidgets import QComboBox

ICONO = Path(__file__).with_name("icono.ico")


def icono_de_la_app() -> QIcon:
    """El icono de la ventana y del `.exe` (Fase 7): `icono.ico`, junto a este módulo."""
    return QIcon(str(ICONO))


def icono_color(color: str) -> QIcon:
    """Cuadradito del color, para el menú y el botón: sin iconos que empaquetar."""
    pixmap = QPixmap(16, 16)
    pixmap.fill(QColor(color))
    pintor = QPainter(pixmap)
    pintor.setPen(QColor("#00000055"))
    pintor.drawRect(0, 0, 15, 15)
    pintor.end()
    return QIcon(pixmap)


def icono_letra(color: str, texto: str) -> QIcon:
    """Una «A» con una barra del color debajo, como el botón de color de Word."""
    pixmap = QPixmap(16, 16)
    pixmap.fill(Qt.GlobalColor.transparent)
    pintor = QPainter(pixmap)
    letra = QFont()
    letra.setBold(True)
    letra.setPixelSize(11)
    pintor.setFont(letra)
    pintor.setPen(QColor(texto))
    pintor.drawText(0, 0, 16, 12, Qt.AlignmentFlag.AlignCenter, "A")
    pintor.fillRect(1, 12, 14, 4, QColor(color))
    pintor.end()
    return QIcon(pixmap)


def fuentes_japonesas(combo: QComboBox, heredada: str) -> None:
    """Llena el desplegable con las fuentes japonesas instaladas.

    La primera opción es «heredar»: cada estilo que no diga nada usa la fuente
    de Normal, y Normal la del editor. Cada nombre se ve con su propia fuente.
    """
    combo.addItem(heredada, "")
    for familia in QFontDatabase.families(QFontDatabase.WritingSystem.Japanese):
        if familia.startswith("@"):  # variantes verticales antiguas de Windows
            continue
        combo.addItem(familia, familia)
        combo.setItemData(combo.count() - 1, QFont(familia), Qt.ItemDataRole.FontRole)
