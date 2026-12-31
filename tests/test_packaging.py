"""The checks that stop the build (``packaging/build_checks.py``)."""
import hashlib
import importlib.util
import io
import json
import re
import tomllib
import zipfile
from pathlib import Path

import pytest

import furiganar
from furiganar.translation import MODEL_FILES, MODEL_PATH

PACKAGING = Path(__file__).resolve().parents[1] / "packaging"
MANIFEST = PACKAGING / "translation_models.json"


def load_script(name):
    spec = importlib.util.spec_from_file_location(name, PACKAGING / f"{name}.py")
    script = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(script)
    return script


build_checks = load_script("build_checks")
fetch_translation_model = load_script("fetch_translation_model")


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


def test_the_version_is_the_same_in_the_app_the_package_and_the_installer():
    project = tomllib.loads((PACKAGING.parent / "pyproject.toml").read_text(encoding="utf-8"))["project"]["version"]
    installer = re.search(r'#define MiVersion "(.+)"', (PACKAGING / "installer.iss").read_text(encoding="utf-8"))
    assert furiganar.__version__ == project == installer[1]


def model_archive(files):
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        for name, content in files.items():
            archive.writestr(name, content)
    return buffer.getvalue()


@pytest.fixture
def two_file_manifest(tmp_path):
    manifest = tmp_path / "models.json"
    manifest.write_text(json.dumps({"en": {n: hashlib.sha256(n.encode()).hexdigest() for n in ("a.bin", "b.bin")}}))
    return manifest


def test_the_downloaded_model_only_writes_the_files_of_the_manifest(tmp_path, two_file_manifest):
    archive = model_archive({"en/a.bin": "a.bin", "en/b.bin": "b.bin", "LICENSE": "text", "../out.bin": "x"})
    fetch_translation_model.extract_models(archive, tmp_path / "models", two_file_manifest)
    written = {path.name: path.read_text() for path in (tmp_path / "models").rglob("*") if path.is_file()}
    assert written == {"a.bin": "a.bin", "b.bin": "b.bin"}


@pytest.mark.parametrize(("files", "message"), [
    ({"en/a.bin": "a.bin"}, "Missing file in the download: en/b.bin"),
    ({"en/a.bin": "a.bin", "en/b.bin": "other"}, "Unexpected SHA-256 in the download: en/b.bin"),
])
def test_a_bad_download_writes_nothing(tmp_path, two_file_manifest, files, message):
    with pytest.raises(SystemExit, match=message):
        fetch_translation_model.extract_models(model_archive(files), tmp_path / "models", two_file_manifest)
    assert not (tmp_path / "models").exists()
