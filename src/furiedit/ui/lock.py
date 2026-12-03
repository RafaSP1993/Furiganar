"""Auto-recovery lock over ``QLockFile``, valid while the process lives rather than 30 s."""

from pathlib import Path

from PySide6.QtCore import QLockFile


class QtLock:
    def __init__(self, path: Path) -> None:
        self._lock = QLockFile(str(path))
        self._lock.setStaleLockTime(0)

    def acquire(self) -> bool:
        return self._lock.tryLock(0)

    def release(self) -> None:
        self._lock.unlock()
