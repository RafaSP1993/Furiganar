"""System dialogs the window opens as the presenters' view (``presenters/ports.py``)."""

from PySide6.QtCore import QMarginsF
from PySide6.QtGui import QPageLayout, QPageSize
from PySide6.QtWidgets import QMessageBox, QWidget

from .. import page
from ..texts import t


def ask_save_changes(parent: QWidget) -> str | None:
    """Return "guardar", "descartar", or None (Cancel)."""
    buttons = QMessageBox.StandardButton
    response = QMessageBox.question(
        parent,
        t("cuadro.cambios.titulo"),
        t("cuadro.cambios.texto"),
        buttons.Save | buttons.Discard | buttons.Cancel,
        buttons.Save,
    )
    if response == buttons.Save:
        return "guardar"
    if response == buttons.Discard:
        return "descartar"
    return None


def ask_recovery(parent: QWidget, name: str, date: str) -> str | None:
    """Return "recuperar", "descartar", or None ("Not now": leave it for next time)."""
    box = QMessageBox(parent)
    box.setIcon(QMessageBox.Icon.Question)
    box.setWindowTitle(t("cuadro.recuperar.titulo"))
    box.setText(t("cuadro.recuperar.texto", nombre=name, fecha=date))
    box.setInformativeText(t("cuadro.recuperar.pregunta"))
    yes = box.addButton(t("cuadro.recuperar.si"), QMessageBox.ButtonRole.AcceptRole)
    no = box.addButton(t("cuadro.recuperar.descartar"), QMessageBox.ButtonRole.DestructiveRole)
    box.addButton(t("cuadro.recuperar.ahora_no"), QMessageBox.ButtonRole.RejectRole)
    box.setDefaultButton(yes)
    box.exec()
    if box.clickedButton() is yes:
        return "recuperar"
    if box.clickedButton() is no:
        return "descartar"
    return None


def show_text(parent: QWidget, title: str, text: str) -> None:
    """Show a box with a title and text (Qt HTML), such as the Statistics one."""
    box = QMessageBox(parent)
    box.setWindowTitle(title)
    box.setText(text)
    box.exec()


def pdf_page() -> QPageLayout:
    """Return the fixed A4 page (``page.py``): the same one page mode uses."""
    margin = page.MARGIN_MM
    return QPageLayout(
        QPageSize(QPageSize.PageSizeId.A4),
        QPageLayout.Orientation.Portrait,
        QMarginsF(margin, margin, margin, margin),
        QPageLayout.Unit.Millimeter,
    )
