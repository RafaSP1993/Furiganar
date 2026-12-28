"""Auto-recovery copies of one window. Does not import Qt."""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path
from typing import Any, Protocol

from .. import recovery
from ..log import get_logger

logger = get_logger(__name__)


class Lock(Protocol):
    """The lock that shows that a window is open."""

    def acquire(self) -> bool:
        """Take the lock if no running process has it. Return whether it worked."""
        ...

    def release(self) -> None:
        """Release the lock and delete its file."""
        ...


LockFactory = Callable[[Path], Lock]


class AutoRecoveryService:
    """Saves the copy of one window and finds the copies of closed windows."""

    def __init__(self, folder: Path, lock_factory: LockFactory, ident: str | None = None) -> None:
        self.folder = Path(folder)
        self.ident = ident or recovery.new_id()
        self._lock_factory = lock_factory
        self._lock: Lock | None = None

    def _lock_path(self, ident: str) -> Path:
        return self.folder / f"{ident}.lock"

    def acquire_lock(self) -> None:
        """Take the lock of this window when it opens. If that fails, the app still works."""
        try:
            self.folder.mkdir(parents=True, exist_ok=True)
            self._lock = self._lock_factory(self._lock_path(self.ident))
            self._lock.acquire()
        except OSError as err:
            logger.warning("Could not create the auto-recovery lock: %s", err)

    def release_lock(self) -> None:
        """Release the lock when the window closes normally."""
        if self._lock is not None:
            self._lock.release()

    def is_window_open(self, ident: str) -> bool:
        """Return whether the window of the copy is still open, in this or another Furiganar."""
        if ident == self.ident:
            return True
        lock = self._lock_factory(self._lock_path(ident))
        if lock.acquire():
            lock.release()
            return False
        return True

    def save(self, html: str, data: dict[str, Any] | None, path: str | None) -> None:
        """Create or update the copy of this window. Raise OSError when it fails."""
        recovery.save(self.folder, self.ident, html, data, path)

    def delete(self) -> None:
        """Delete the copy of this window, if any."""
        recovery.delete(self.folder, self.ident)

    def pending(self) -> list[dict[str, Any]]:
        """Return the copies of windows that are no longer open, newest first."""
        return recovery.pending(self.folder, self.is_window_open)

    def load(self, ident: str) -> tuple[str, dict[str, Any]]:
        """Return ``(editor content, document data)`` of a copy."""
        return recovery.load(self.folder, ident)

    def discard(self, ident: str) -> None:
        """Delete the copy of another window."""
        recovery.delete(self.folder, ident)


__all__ = ["AutoRecoveryService", "Lock", "LockFactory"]
