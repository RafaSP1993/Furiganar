"""Los cuadros del sistema que abre la ventana como vista de los presentadores (`presenters/puertos.py`).

Salen de `main_window.py` en F3.4: los métodos de los puertos se quedan en la ventana, con sus nombres, y llaman a
estas funciones. Solo preguntan y pintan; qué se hace con la respuesta lo decide el presentador (ADR-20).
"""
from PySide6.QtCore import QMarginsF
from PySide6.QtGui import QPageLayout, QPageSize
from PySide6.QtWidgets import QMessageBox, QWidget

from .. import pagina
from ..textos import t


def preguntar_guardar_cambios(padre: QWidget) -> str | None:
    """«guardar», «descartar» o None (Cancelar)."""
    B = QMessageBox.StandardButton
    resp = QMessageBox.question(
        padre,
        t("cuadro.cambios.titulo"),
        t("cuadro.cambios.texto"),
        B.Save | B.Discard | B.Cancel,
        B.Save,
    )
    if resp == B.Save:
        return "guardar"
    if resp == B.Discard:
        return "descartar"
    return None  # Cancel


def preguntar_recuperacion(padre: QWidget, nombre: str, fecha: str) -> str | None:
    """«recuperar», «descartar» o None («Ahora no»: se queda para la próxima vez)."""
    caja = QMessageBox(padre)
    caja.setIcon(QMessageBox.Icon.Question)
    caja.setWindowTitle(t("cuadro.recuperar.titulo"))
    caja.setText(t("cuadro.recuperar.texto", nombre=nombre, fecha=fecha))
    caja.setInformativeText(t("cuadro.recuperar.pregunta"))
    si = caja.addButton(t("cuadro.recuperar.si"), QMessageBox.ButtonRole.AcceptRole)
    no = caja.addButton(t("cuadro.recuperar.descartar"), QMessageBox.ButtonRole.DestructiveRole)
    caja.addButton(t("cuadro.recuperar.ahora_no"), QMessageBox.ButtonRole.RejectRole)
    caja.setDefaultButton(si)
    caja.exec()
    if caja.clickedButton() is si:
        return "recuperar"
    if caja.clickedButton() is no:
        return "descartar"
    return None


def mostrar_texto(padre: QWidget, titulo: str, texto: str) -> None:
    """Un cuadro con un título y un texto (HTML de Qt), como el de Estadísticas."""
    caja = QMessageBox(padre)
    caja.setWindowTitle(titulo)
    caja.setText(texto)
    caja.exec()


def hoja_pdf() -> QPageLayout:
    """La página fija de la v1 (pagina.py): la misma que usa el modo página."""
    m = pagina.MARGEN_MM
    return QPageLayout(
        QPageSize(QPageSize.PageSizeId.A4),
        QPageLayout.Orientation.Portrait,
        QMarginsF(m, m, m, m),
        QPageLayout.Unit.Millimeter,
    )
