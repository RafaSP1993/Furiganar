"""Fixtures comunes de los tests (6i.2, F3.5).

Las de aquí son para los tests de Qt (`test_*_qt.py`, marcador `qt`). Este archivo no importa Qt al cargarse:
los tests de lógica y la prueba de RNF-03 (que bloquea PySide6 en un subproceso) tienen que seguir funcionando
sin PySide6 instalado. Cada fixture importa lo que necesita dentro.
"""
import pytest


@pytest.fixture(scope="session")
def bot(qapp, request):
    """El `QtBot` de pytest-qt para toda la sesión (las esperas de `qt_comun`).

    `qapp` es la `QApplication` de pytest-qt. Las ventanas de los tests son de módulo y el `qtbot` de pytest-qt
    es de función: por eso aquí se crea uno propio, que `qt_comun` usa para `waitSignal`, `waitCallback`,
    `waitUntil` y `wait`.
    """
    import qt_comun
    from pytestqt.qtbot import QtBot

    qt_comun.BOT = QtBot(request)
    yield qt_comun.BOT
    qt_comun.BOT = None


@pytest.fixture(scope="module")
def ajustes_guardados(bot, tmp_path_factory):
    """Las `QSettings` de la app en un archivo temporal: los tests de Qt no tocan las del usuario.

    La ventana las pide con `QSettings("FuriEdit", "FuriEdit")`; aquí esa llamada devuelve el archivo temporal (se
    cambia en `ui/main_window.py`, que es el único sitio que las crea). Así valen también en un proceso que no puede
    escribir en el registro —un token restringido: `setValue` daría `AccessError` y la lectura, el valor viejo—. Los
    tests que dependen de esta fixture llevan a la suya la geometría que guarda la ventana al cerrarse, y el archivo
    temporal se desecha al acabar el módulo.
    """
    from PySide6.QtCore import QSettings

    import furiedit.ui.main_window as main_window

    ruta = tmp_path_factory.mktemp("ajustes") / "ajustes.ini"
    ajustes = QSettings(str(ruta), QSettings.Format.IniFormat)
    # Los valores reales, como punto de partida (solo se leen); lo que escriban los tests, al archivo temporal.
    reales = QSettings("FuriEdit", "FuriEdit")
    for clave in reales.allKeys():
        ajustes.setValue(clave, reales.value(clave))
    original = main_window.QSettings
    main_window.QSettings = lambda *args, **kwargs: ajustes  # type: ignore[assignment]
    try:
        yield ajustes
    finally:
        main_window.QSettings = original
        ajustes.sync()
