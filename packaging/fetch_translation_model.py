"""Download the translation model from its GitHub release to the folder that the build packs."""

from __future__ import annotations

import hashlib
import io
import json
import sys
import urllib.request
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MODELS = ROOT / "src" / "furiganar" / "translation_models"
MANIFEST = ROOT / "packaging" / "translation_models.json"
URL = "https://github.com/RafaSP1993/Furiganar/releases/download/translation-model-1/translation-model-1.zip"


def extract_models(archive: bytes, folder: Path, manifest: Path) -> None:
    """Write the files of ``manifest`` in ``folder``. Write none if one is missing or has another SHA-256."""
    contents: dict[Path, bytes] = {}
    with zipfile.ZipFile(io.BytesIO(archive)) as stream:
        for language, files in json.loads(manifest.read_text(encoding="utf-8")).items():
            for name, expected in files.items():
                member = f"{language}/{name}"
                if member not in stream.namelist():
                    raise SystemExit(f"Missing file in the download: {member}")
                content = stream.read(member)
                if hashlib.sha256(content).hexdigest() != expected:
                    raise SystemExit(f"Unexpected SHA-256 in the download: {member}")
                contents[folder / language / name] = content
    for path, content in contents.items():
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(content)


def main() -> int:
    with urllib.request.urlopen(URL) as response:
        archive = response.read()
    extract_models(archive, MODELS, MANIFEST)
    print("Translation model in", MODELS)
    return 0


if __name__ == "__main__":
    sys.exit(main())
