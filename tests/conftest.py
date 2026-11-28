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
def ajustes_guardados(bot):
    """Los `QSettings` de FuriEdit como estaban: se copian al empezar el módulo y se devuelven al acabar
    (también la geometría que guarda la ventana al cerrarse). Las ventanas que dependen de esta fixture se
    cierran antes de que se devuelvan."""
    from PySide6.QtCore import QSettings

    ajustes = QSettings("FuriEdit", "FuriEdit")
    copia = {k: ajustes.value(k) for k in ajustes.allKeys()}
    yield ajustes
    for k in ajustes.allKeys():
        if k not in copia:
            ajustes.remove(k)
    for k, valor in copia.items():
        ajustes.setValue(k, valor)
    ajustes.sync()
