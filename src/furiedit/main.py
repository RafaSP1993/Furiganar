"""Punto de entrada de la aplicación."""
import sys

from PySide6.QtCore import QLibraryInfo, QLocale, QTranslator
from PySide6.QtWidgets import QApplication

from .log import configure_logging
from .ui.main_window import MainWindow


def _instalar_traduccion(app: QApplication) -> None:
    """Pone en español los textos propios de Qt (botones Guardar, Cancelar…)."""
    traductor = QTranslator(app)
    carpeta = QLibraryInfo.path(QLibraryInfo.LibraryPath.TranslationsPath)
    if traductor.load(QLocale(QLocale.Language.Spanish), "qtbase", "_", carpeta):
        app.installTranslator(traductor)


def main() -> None:
    configure_logging()
    app = QApplication(sys.argv)
    app.setOrganizationName("FuriEdit")  # carpeta de datos: …/FuriEdit/FuriEdit
    app.setApplicationName("FuriEdit")
    _instalar_traduccion(app)
    win = MainWindow()
    win.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
