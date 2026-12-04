"""Shared fixtures for the test suite."""

import os
import sys

import pytest

if sys.platform == "win32":
    os.environ.setdefault("QTWEBENGINE_DISABLE_SANDBOX", "1")


@pytest.fixture(scope="session")
def bot(qapp, request):
    """Session-wide `QtBot` from pytest-qt (backs the `qt_common` waits)."""
    import qt_common
    from pytestqt.qtbot import QtBot

    qt_common.BOT = QtBot(request)
    yield qt_common.BOT
    qt_common.BOT = None


@pytest.fixture(scope="module")
def saved_settings(bot, tmp_path_factory):
    """The app's `QSettings` in a temporary file, so Qt tests never touch the user's settings."""
    from PySide6.QtCore import QSettings

    import furiganar.ui.main_window as main_window

    path = tmp_path_factory.mktemp("ajustes") / "ajustes.ini"
    settings = QSettings(str(path), QSettings.Format.IniFormat)
    real_settings = QSettings("Furiganar", "Furiganar")
    for key in real_settings.allKeys():
        settings.setValue(key, real_settings.value(key))
    original_class = main_window.QSettings
    main_window.QSettings = lambda *args, **kwargs: settings  # type: ignore[assignment]
    try:
        yield settings
    finally:
        main_window.QSettings = original_class
        settings.sync()
