"""Name, version and copyright that Windows shows for ``Furiganar.exe``."""

from __future__ import annotations

NAME = "Furiganar"
PUBLISHER = "RafaSP1993"
DESCRIPTION = "Japanese text editor with furigana"
COPYRIGHT = f"Copyright (c) 2026 {PUBLISHER}"


def version_strings(version: str) -> dict[str, str]:
    """Return the text fields of the version resource."""
    return {
        "CompanyName": PUBLISHER,
        "FileDescription": DESCRIPTION,
        "FileVersion": version,
        "InternalName": NAME,
        "LegalCopyright": COPYRIGHT,
        "OriginalFilename": f"{NAME}.exe",
        "ProductName": NAME,
        "ProductVersion": version,
    }


def version_numbers(version: str) -> tuple[int, int, int, int]:
    """Return the four numbers that Windows uses to compare versions."""
    major, minor, patch = (int(part) for part in version.split("."))
    return major, minor, patch, 0
