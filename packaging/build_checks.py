"""Checks that stop the build when the translation model or the ctranslate2 build is not the expected one."""

from __future__ import annotations

import hashlib
import json
from importlib.metadata import PackageNotFoundError, version
from pathlib import Path

OWN_BUILD = "+onednn"


def model_problems(folder: Path, manifest: Path) -> list[str]:
    """Return one line per model file that differs from ``manifest`` and per folder that is not in it."""
    models = json.loads(manifest.read_text(encoding="utf-8"))
    # The build packs the whole folder: a model that is no longer used would go into the application.
    extra = [path for path in sorted(folder.iterdir()) if path.is_dir() and path.name not in models]
    problems = [f"Translation model folder that must not be distributed: {path}" for path in extra]
    for language, files in models.items():
        for name, expected in files.items():
            path = folder / language / name
            if not path.is_file():
                problems.append(f"Missing translation model file: {path}")
            elif hashlib.sha256(path.read_bytes()).hexdigest() != expected:
                problems.append(f"Unexpected SHA-256 in translation model file: {path}")
    return problems


def ctranslate2_problems() -> list[str]:
    """Return why the installed ctranslate2 cannot be distributed. The PyPI one contains Intel and NVIDIA parts."""
    try:
        installed = version("ctranslate2")
    except PackageNotFoundError:
        return ["ctranslate2 is not installed"]
    if installed.endswith(OWN_BUILD):
        return []
    return [f"ctranslate2 {installed} is not the build made with packaging/build_ctranslate2.py ({OWN_BUILD})"]


def check_build(folder: Path, manifest: Path) -> None:
    """Stop the build with every problem found."""
    problems = model_problems(folder, manifest) + ctranslate2_problems()
    if problems:
        raise SystemExit("\n".join(problems))
