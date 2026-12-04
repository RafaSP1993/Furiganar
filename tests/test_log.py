"""Logging setup (``log.py``): console, file fallback, and duplicate-handler prevention."""

import io
import logging

import pytest

from furiganar import log


@pytest.fixture(autouse=True)
def only_import_null_handler():
    """Start each test with the package logger as imported, and restore it afterwards."""
    root = logging.getLogger(log.PACKAGE_LOGGER)
    before = list(root.handlers)
    root.handlers = [h for h in before if isinstance(h, logging.NullHandler)]
    yield
    for handler in list(root.handlers):
        if handler not in before:
            handler.close()
    root.handlers = before


def real_handlers() -> list[logging.Handler]:
    return [h for h in logging.getLogger(log.PACKAGE_LOGGER).handlers if not isinstance(h, logging.NullHandler)]


def test_with_console_writes_to_stderr(monkeypatch):
    output = io.StringIO()
    monkeypatch.setattr(log.sys, "stderr", output)
    log.configure_logging()
    log.get_logger("furiganar.test").warning("hello")
    assert "hello" in output.getvalue()


def test_without_console_writes_to_file(monkeypatch, tmp_path):
    monkeypatch.setattr(log.sys, "stderr", None)
    monkeypatch.setattr(log, "log_file", lambda: tmp_path / "furiganar.log")
    log.configure_logging()
    log.get_logger("furiganar.test").warning("hello")
    assert "hello" in (tmp_path / "furiganar.log").read_text(encoding="utf-8")


def test_unopenable_file_does_not_crash(monkeypatch, tmp_path):
    monkeypatch.setattr(log.sys, "stderr", None)
    (tmp_path / "file").write_text("not a directory", encoding="utf-8")
    monkeypatch.setattr(log, "log_file", lambda: tmp_path / "file" / "furiganar.log")
    log.configure_logging()
    log.get_logger("furiganar.test").warning("does not crash")
    assert real_handlers() == []


def test_without_localappdata_does_not_crash(monkeypatch):
    monkeypatch.setattr(log.sys, "stderr", None)
    monkeypatch.delenv("LOCALAPPDATA", raising=False)
    log.configure_logging()
    log.get_logger("furiganar.test").warning("does not crash")
    assert real_handlers() == []


def test_handlers_are_not_duplicated(monkeypatch):
    output = io.StringIO()
    monkeypatch.setattr(log.sys, "stderr", output)
    log.configure_logging()
    log.configure_logging()
    assert len(real_handlers()) == 1


def test_import_null_handler_does_not_block_configuration(monkeypatch):
    output = io.StringIO()
    monkeypatch.setattr(log.sys, "stderr", output)
    assert any(isinstance(h, logging.NullHandler) for h in logging.getLogger(log.PACKAGE_LOGGER).handlers)
    log.configure_logging()
    log.get_logger("furiganar.test").warning("visible")
    assert "visible" in output.getvalue()
