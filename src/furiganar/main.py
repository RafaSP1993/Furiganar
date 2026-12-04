"""Application entry point."""

import asyncio
import os
import sys

from PySide6.QtCore import QSettings
from PySide6.QtWidgets import QApplication

from . import webengine
from .log import configure_logging
from .ui.icons import app_icon
from .ui.main_window import MainWindow
from .ui.translations import apply_initial_language


def main() -> None:
    configure_logging()
    if webengine.is_test_command(sys.argv):
        sys.exit(webengine.run_test())
    webengine.prepare()
    app = QApplication(sys.argv)
    app.setOrganizationName("Furiganar")
    app.setApplicationName("Furiganar")
    app.setWindowIcon(app_icon())
    apply_initial_language(QSettings("Furiganar", "Furiganar"))
    os.environ.setdefault("QT_API", "pyside6")
    import qasync

    loop = qasync.QEventLoop(app)
    asyncio.set_event_loop(loop)
    window = MainWindow()
    window.show()
    with loop:
        code = loop.run_forever()
    sys.exit(code if isinstance(code, int) else 0)


if __name__ == "__main__":
    main()
