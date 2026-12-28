"""Logging configuration of the app."""

import logging
import os
import sys
from pathlib import Path

PACKAGE_LOGGER = "furiganar"


def get_logger(name: str) -> logging.Logger:
    """Return the logger with this name."""
    return logging.getLogger(name)


def log_file() -> Path | None:
    """Return the path of the app log, or None when ``%LOCALAPPDATA%`` is unset."""
    base = os.environ.get("LOCALAPPDATA")
    if not base:
        return None
    return Path(base) / "Furiganar" / "Furiganar" / "furiganar.log"


def configure_logging(level: int = logging.INFO) -> None:
    """Configure the app logging. More calls only change the level."""
    root = logging.getLogger(PACKAGE_LOGGER)
    real_handlers = [h for h in root.handlers if not isinstance(h, logging.NullHandler)]
    if real_handlers:
        root.setLevel(level)
        return
    handler = _handler()
    handler.setFormatter(logging.Formatter("%(asctime)s [%(levelname)s] %(name)s: %(message)s", datefmt="%H:%M:%S"))
    root.addHandler(handler)
    root.setLevel(level)


def _handler() -> logging.Handler:
    """Return a handler for stderr or, without it, for the log file. If both fail, it writes nothing."""
    if sys.stderr is not None:
        return logging.StreamHandler(sys.stderr)
    path = log_file()
    if path is None:
        return logging.NullHandler()
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        return logging.FileHandler(path, encoding="utf-8")
    except OSError:
        return logging.NullHandler()


logging.getLogger(PACKAGE_LOGGER).addHandler(logging.NullHandler())
