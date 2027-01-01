"""The decision to disable the QtWebEngine sandbox (`webengine.py`), with no view opened."""

import json
from pathlib import Path

import pytest

from furiganar import webengine


@pytest.fixture(autouse=True)
def entorno(monkeypatch, tmp_path):
    """Set up a clean Qt environment, a temporary cache file and a fixed fingerprint."""
    monkeypatch.delenv(webengine.DISABLE_VAR, raising=False)
    monkeypatch.delenv("QTWEBENGINE_CHROMIUM_FLAGS", raising=False)
    monkeypatch.setattr(webengine, "_cache_path", lambda: tmp_path / "webengine.json")
    monkeypatch.setattr(webengine, "_fingerprint", lambda: "huella-1")
    return tmp_path


def write_cache(tmp_path, fingerprint="huella-1", sandbox=False):
    """Write a cache file with the given fingerprint and sandbox result."""
    (tmp_path / "webengine.json").write_text(json.dumps({"huella": fingerprint, "sandbox": sandbox}), encoding="utf-8")


@pytest.fixture
def prueba(monkeypatch):
    """Stub the out-of-process probe and record its calls."""
    calls = []

    def stub(result):
        def _probe():
            calls.append(result)
            return result

        monkeypatch.setattr(webengine, "_test_in_process", _probe)
        return calls

    return stub


def test_without_cache_removes_sandbox_and_saves_it(entorno, prueba):
    calls = prueba(False)
    assert webengine.prepare() is True
    assert webengine.os.environ[webengine.DISABLE_VAR] == "1"
    assert calls == [False]
    assert json.loads((entorno / "webengine.json").read_text(encoding="utf-8")) == {
        "huella": "huella-1",
        "sandbox": False,
    }


def test_without_cache_and_sandbox_works_touches_nothing(entorno, prueba):
    prueba(True)
    assert webengine.prepare() is False
    assert webengine.DISABLE_VAR not in webengine.os.environ
    assert json.loads((entorno / "webengine.json").read_text(encoding="utf-8"))["sandbox"] is True


def test_cache_without_sandbox_does_not_probe_again(entorno, prueba):
    write_cache(entorno, sandbox=False)
    calls = prueba(True)
    assert webengine.prepare() is True
    assert webengine.os.environ[webengine.DISABLE_VAR] == "1"
    assert calls == []


def test_cache_with_sandbox_does_not_probe_again(entorno, prueba):
    write_cache(entorno, sandbox=True)
    calls = prueba(False)
    assert webengine.prepare() is False
    assert webengine.DISABLE_VAR not in webengine.os.environ
    assert calls == []


def test_changed_environment_triggers_new_probe(entorno, prueba):
    write_cache(entorno, fingerprint="otra", sandbox=True)
    calls = prueba(False)
    assert webengine.prepare() is True
    assert calls == [False]
    assert json.loads((entorno / "webengine.json").read_text(encoding="utf-8"))["huella"] == "huella-1"


def test_user_variable_wins(entorno, prueba, monkeypatch):
    monkeypatch.setenv(webengine.DISABLE_VAR, "1")
    calls = prueba(True)
    assert webengine.prepare() is False
    assert calls == []


def test_user_qt_options_win(entorno, prueba, monkeypatch):
    monkeypatch.setenv("QTWEBENGINE_CHROMIUM_FLAGS", "--disable-gpu")
    calls = prueba(True)
    assert webengine.prepare() is False
    assert calls == []


def test_inconclusive_probe_stores_nothing(entorno, prueba):
    prueba(None)
    assert webengine.prepare() is False
    assert webengine.DISABLE_VAR not in webengine.os.environ
    assert not (entorno / "webengine.json").exists()


def test_unreadable_cache_triggers_new_probe(entorno, prueba):
    (entorno / "webengine.json").write_text("{ esto no es json", encoding="utf-8")
    calls = prueba(False)
    assert webengine.prepare() is True
    assert calls == [False]


def test_unwritable_cache_still_applies_result(entorno, prueba, monkeypatch):
    monkeypatch.setattr(webengine, "_cache_path", lambda: entorno / "archivo" / "webengine.json")
    (entorno / "archivo").write_text("no soy una carpeta", encoding="utf-8")
    prueba(False)
    assert webengine.prepare() is True
    assert webengine.os.environ[webengine.DISABLE_VAR] == "1"


def test_test_in_process_translates_exit_code(monkeypatch):
    class Result:
        def __init__(self, returncode):
            self.returncode = returncode

    def run_stub(code):
        monkeypatch.setattr(webengine.subprocess, "run", lambda *a, **k: Result(code))

    run_stub(0)
    assert webengine._test_in_process() is True
    run_stub(1)
    assert webengine._test_in_process() is False
    run_stub(2)
    assert webengine._test_in_process() is False


def test_test_in_process_when_nothing_can_be_launched(monkeypatch):
    def run_broken(*args, **kwargs):
        raise OSError("no se puede lanzar")

    monkeypatch.setattr(webengine.subprocess, "run", run_broken)
    assert webengine._test_in_process() is None


def test_probe_uses_argument_when_frozen_exe(monkeypatch):
    monkeypatch.setattr(webengine.sys, "executable", r"C:\app\Furiganar.exe")
    monkeypatch.setattr(webengine.sys, "frozen", True, raising=False)
    assert webengine._test_command() == [r"C:\app\Furiganar.exe", webengine.TEST_ARG]
    monkeypatch.delattr(webengine.sys, "frozen")


def test_probe_uses_argument_when_sys_executable_is_not_python(monkeypatch):
    monkeypatch.setattr(webengine.sys, "executable", r"C:\venv\Scripts\furiganar.exe")
    assert webengine._test_command() == [r"C:\venv\Scripts\furiganar.exe", webengine.TEST_ARG]


def test_probe_uses_dash_m_when_running_as_python(monkeypatch):
    for name in ("python.exe", "pythonw.exe"):
        executable = str(Path("Python312") / name)
        monkeypatch.setattr(webengine.sys, "executable", executable)
        assert webengine._test_command() == [executable, "-m", "furiganar.webengine"]


def test_exe_recognizes_its_test_command():
    assert webengine.is_test_command(["Furiganar.exe", "--probar-webengine"]) is True
    assert webengine.is_test_command(["Furiganar.exe"]) is False
