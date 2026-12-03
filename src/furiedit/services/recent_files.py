"""File → Open recent: the list stored in view preferences. Does not import Qt."""

from __future__ import annotations

from pathlib import Path
from typing import Protocol

from .. import recent_files

SETTINGS_KEY = "archivos/recientes"


class SettingsReader(Protocol):
    """View preferences (``QSettings``) for reading and writing."""

    def read(self, key: str) -> object: ...

    def write(self, key: str, value: object) -> None: ...


class RecentFilesService:
    def __init__(self, settings: SettingsReader) -> None:
        self._settings = settings

    def items(self) -> list[str]:
        """Return the stored list, cleaned (QSettings gives a string for one item and None for none)."""
        return recent_files.clean(self._settings.read(SETTINGS_KEY))

    def add(self, path: Path | str) -> None:
        """Put an opened or saved document first."""
        self._settings.write(SETTINGS_KEY, recent_files.add(self.items(), str(path)))

    def remove(self, path: str) -> None:
        """Drop an entry whose file no longer exists."""
        self._settings.write(SETTINGS_KEY, recent_files.remove(self.items(), path))


__all__ = ["SETTINGS_KEY", "RecentFilesService", "SettingsReader"]
