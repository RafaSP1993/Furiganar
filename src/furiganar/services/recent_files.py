"""The recent file list, stored in the app settings. Does not import Qt."""

from __future__ import annotations

from pathlib import Path
from typing import Protocol

from .. import recent_files

SETTINGS_KEY = "archivos/recientes"


class SettingsReader(Protocol):
    """Reads and writes the app settings (``QSettings``)."""

    def read(self, key: str) -> object: ...

    def write(self, key: str, value: object) -> None: ...


class RecentFilesService:
    """The recent file list of File → Open recent."""

    def __init__(self, settings: SettingsReader) -> None:
        self._settings = settings

    def items(self) -> list[str]:
        """Return the stored list, clean. QSettings gives a string for one item and None for none."""
        return recent_files.clean(self._settings.read(SETTINGS_KEY))

    def add(self, path: Path | str) -> None:
        """Put a document first in the list."""
        self._settings.write(SETTINGS_KEY, recent_files.add(self.items(), str(path)))

    def remove(self, path: str) -> None:
        """Remove a document from the list."""
        self._settings.write(SETTINGS_KEY, recent_files.remove(self.items(), path))


__all__ = ["SETTINGS_KEY", "RecentFilesService", "SettingsReader"]
