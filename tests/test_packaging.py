"""The checks that stop the build (``packaging/build_checks.py``)."""
import hashlib
import importlib.util
import json
from pathlib import Path

import pytest

from furiganar.translation import MODEL_FILES, MODEL_PATH

PACKAGING = Path(__file__).resolve().parents[1] / "packaging"
MANIFEST = PACKAGING / "translation_models.json"

spec = importlib.util.spec_from_file_location("build_checks", PACKAGING / "build_checks.py")
build_checks = importlib.util.module_from_spec(spec)
spec.loader.exec_module(build_checks)


def test_the_manifest_lists_the_files_the_app_needs():
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    assert set(manifest) == {MODEL_PATH.name}
    for files in manifest.values():
        assert set(files) == set(MODEL_FILES)
        assert all(len(digest) == 64 for digest in files.values())


def test_model_check_names_the_missing_or_changed_file(tmp_path):
    manifest = tmp_path / "models.json"
    names = ("good.bin", "changed.bin", "missing.bin")
    manifest.write_text(json.dumps({"en": {n: hashlib.sha256(n.encode()).hexdigest() for n in names}}))
    folder = tmp_path / "en"
    folder.mkdir()
    (folder / "good.bin").write_bytes(b"good.bin")
    (folder / "changed.bin").write_bytes(b"other")
    problems = build_checks.model_problems(tmp_path, manifest)
    assert len(problems) == 2
    assert "SHA-256" in problems[0] and str(folder / "changed.bin") in problems[0]
    assert "Missing" in problems[1] and str(folder / "missing.bin") in problems[1]


def test_a_model_that_is_not_in_the_manifest_stops_the_build(tmp_path):
    manifest = tmp_path / "models.json"
    manifest.write_text(json.dumps({"en": {}}))
    for name in ("en", "es"):
        (tmp_path / name).mkdir()
    problems = build_checks.model_problems(tmp_path, manifest)
    assert len(problems) == 1 and str(tmp_path / "es") in problems[0]


@pytest.mark.parametrize(("installed", "accepted"), [("4.9.2+onednn", True), ("4.9.2", False)])
def test_only_the_own_ctranslate2_build_is_accepted(monkeypatch, installed, accepted):
    monkeypatch.setattr(build_checks, "version", lambda _name: installed)
    assert (build_checks.ctranslate2_problems() == []) is accepted


def test_the_build_stops_with_every_problem(tmp_path, monkeypatch):
    monkeypatch.setattr(build_checks, "version", lambda _name: "4.9.2")
    with pytest.raises(SystemExit) as stop:
        build_checks.check_build(tmp_path, MANIFEST)
    assert len(str(stop.value).splitlines()) == len(MODEL_FILES) + 1
