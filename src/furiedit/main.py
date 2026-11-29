"""Punto de entrada de la aplicación."""
import asyncio
import os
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
    # Un solo bucle de eventos (ADR-22, 6i.3): el de Qt, que qasync hace servir también de bucle de asyncio. Se
    # importa aquí, con la librería de Qt ya elegida: qasync la busca al importarse.
    os.environ.setdefault("QT_API", "pyside6")
    import qasync

    bucle = qasync.QEventLoop(app)
    asyncio.set_event_loop(bucle)
    win = MainWindow()
    win.show()
    with bucle:
        codigo = bucle.run_forever()  # devuelve al cerrar la última ventana, como app.exec()
    sys.exit(codigo if isinstance(codigo, int) else 0)


if __name__ == "__main__":
    main()
