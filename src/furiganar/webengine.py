"""The QtWebEngine sandbox and what to do when it does not start; set before the first view."""

from __future__ import annotations

import json
import os
import platform
import subprocess
import sys
from pathlib import Path
from typing import Any

from .log import get_logger

logger = get_logger(__name__)

DISABLE_VAR = "QTWEBENGINE_DISABLE_SANDBOX"
QT_VARIABLES = ("QTWEBENGINE_CHROMIUM_FLAGS", "QTWEBENGINE_DISABLE_SANDBOX")
TEST_ARG = "--probar-webengine"
TEST_TIMEOUT_MS = 10000
LAUNCH_TIMEOUT_S = 25
_NO_WINDOW = 0x08000000 if sys.platform == "win32" else 0


def prepare() -> bool:
    """Remove the sandbox when it does not start on this machine; return True when removed."""
    if any(os.environ.get(variable) for variable in QT_VARIABLES):
        logger.info("The QtWebEngine sandbox is decided by the user (Qt variables): leaving it alone.")
        return False
    fingerprint = _fingerprint()
    cached = _read_cache()
    if cached is not None and cached.get("huella") == fingerprint:
        if cached.get("sandbox") is False:
            logger.info(
                "The QtWebEngine sandbox was already tested on this machine and does not start: removing it "
                "for this process."
            )
            os.environ[DISABLE_VAR] = "1"
            return True
        logger.debug("The QtWebEngine sandbox was already tested on this machine and starts: leaving it alone.")
        return False
    starts = _test_in_process()
    if starts is None:
        logger.warning(
            "Could not test the QtWebEngine sandbox; leaving it alone."
        )
        return False
    _write_cache(fingerprint, starts)
    if starts:
        logger.info("The QtWebEngine sandbox starts on this machine: leaving it alone.")
        return False
    logger.warning("The QtWebEngine sandbox does not start on this machine: removing it for this process.")
    os.environ[DISABLE_VAR] = "1"
    return True


def run_test() -> int:
    """Run the test in its own process: 0 when the sandbox starts (the view loads), 1 otherwise."""
    from PySide6.QtCore import QTimer, QUrl
    from PySide6.QtWebEngineCore import QWebEnginePage, QWebEngineProfile
    from PySide6.QtWebEngineWidgets import QWebEngineView
    from PySide6.QtWidgets import QApplication

    app = QApplication([])
    profile = QWebEngineProfile(app)
    view = QWebEngineView()
    view.setPage(QWebEnginePage(profile, view))
    state = {"finished": False}

    def finish(ok: bool) -> None:
        if not state["finished"]:
            state["finished"] = True
            app.exit(0 if ok else 1)

    view.loadFinished.connect(finish)
    view.load(QUrl("about:blank"))
    QTimer.singleShot(TEST_TIMEOUT_MS, lambda: finish(False))
    return int(app.exec())


def is_test_command(argv: list[str]) -> bool:
    """Return whether this run is the .exe asking itself for the test."""
    return TEST_ARG in argv


def _test_command() -> list[str]:
    """Return how the app asks itself for the test."""
    if getattr(sys, "frozen", False) or not Path(sys.executable).name.lower().startswith("python"):
        return [sys.executable, TEST_ARG]
    return [sys.executable, "-m", "furiganar.webengine"]


def _test_in_process() -> bool | None:
    """Run ``run_test()`` in another process; None if it could not launch or timed out (the sandbox is kept)."""
    try:
        result = subprocess.run(
            _test_command(),
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            timeout=LAUNCH_TIMEOUT_S,
            creationflags=_NO_WINDOW,
        )
    except (OSError, subprocess.TimeoutExpired):
        return None
    return result.returncode == 0


def _fingerprint() -> str:
    """Return what identifies the environment: if Qt or Windows changes, test again."""
    from PySide6 import __version__ as pyside
    from PySide6.QtCore import qVersion

    return f"{qVersion()}|{pyside}|{platform.platform()}"


def _cache_path() -> Path | None:
    """Return ``%LOCALAPPDATA%\\Furiganar\\Furiganar\\webengine.json``, the folder QtWebEngine uses for its cache."""
    base = os.environ.get("LOCALAPPDATA")
    if not base:
        return None
    return Path(base) / "Furiganar" / "Furiganar" / "webengine.json"


def _read_cache() -> dict[str, Any] | None:
    path = _cache_path()
    if path is None:
        return None
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    return data if isinstance(data, dict) else None


def _write_cache(fingerprint: str, starts: bool) -> None:
    """A write failure must not prevent the app from starting: ignore it."""
    path = _cache_path()
    if path is None:
        return
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps({"huella": fingerprint, "sandbox": starts}), encoding="utf-8")
    except OSError:
        pass


if __name__ == "__main__":
    sys.exit(run_test())
