"""Auto-recovery lock with ``QLockFile``. It is valid while its process runs."""

from pathlib import Path

from PySide6.QtCore import QLockFile


class QtLock:
    """The ``Lock`` of the app, stored in a file."""

    def __init__(self, path: Path) -> None:
        self._lock = QLockFile(str(path))
        self._lock.setStaleLockTime(0)

    def acquire(self) -> bool:
        return self._lock.tryLock(0)

    def release(self) -> None:
        self._lock.unlock()
