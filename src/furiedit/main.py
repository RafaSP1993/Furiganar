"""Punto de entrada de la aplicación."""

import asyncio
import os
import sys

from PySide6.QtCore import QSettings
from PySide6.QtWidgets import QApplication

from .log import configure_logging
from .ui.iconos import icono_de_la_app
from .ui.main_window import MainWindow
from .ui.traduccion import aplicar_idioma_inicial


def main() -> None:
    configure_logging()
    app = QApplication(sys.argv)
    app.setOrganizationName("FuriEdit")  # carpeta de datos: …/FuriEdit/FuriEdit
    app.setApplicationName("FuriEdit")
    app.setWindowIcon(icono_de_la_app())  # la ventana y el .exe (Fase 7)
    # El idioma de la interfaz (RF-43): el guardado o, la primera vez, el de Windows; y la traducción de Qt (H-32).
    aplicar_idioma_inicial(QSettings("FuriEdit", "FuriEdit"))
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
