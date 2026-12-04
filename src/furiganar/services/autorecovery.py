"""Auto-recovery copies for one window. Does not import Qt."""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path
from typing import Any, Protocol

from .. import recovery
from ..log import get_logger

logger = get_logger(__name__)


class Lock(Protocol):
    def acquire(self) -> bool:
        """Take the lock if free (or if its process no longer exists); return whether it was taken."""
        ...

    def release(self) -> None:
        """Release it and delete its file."""
        ...


LockFactory = Callable[[Path], Lock]


class AutoRecoveryService:
    def __init__(self, folder: Path, lock_factory: LockFactory, ident: str | None = None) -> None:
        self.folder = Path(folder)
        self.ident = ident or recovery.new_id()
        self._lock_factory = lock_factory
        self._lock: Lock | None = None

    def _lock_path(self, ident: str) -> Path:
        return self.folder / f"{ident}.lock"

    def acquire_lock(self) -> None:
        """Called when opening the window. If the folder cannot be created, the app runs without copies."""
        try:
            self.folder.mkdir(parents=True, exist_ok=True)
            self._lock = self._lock_factory(self._lock_path(self.ident))
            self._lock.acquire()
        except OSError as err:
            logger.warning("Could not create the auto-recovery lock: %s", err)

    def release_lock(self) -> None:
        """Called when closing the window cleanly."""
        if self._lock is not None:
            self._lock.release()

    def is_window_open(self, ident: str) -> bool:
        """Return whether the copy's window is still open (in this or another Furiganar)."""
        if ident == self.ident:
            return True
        lock = self._lock_factory(self._lock_path(ident))
        if lock.acquire():
            lock.release()
            return False
        return True

    def save(self, html: str, data: dict[str, Any] | None, path: str | None) -> None:
        """Create or refresh this window's copy. Raises OSError when it cannot."""
        recovery.save(self.folder, self.ident, html, data, path)

    def delete(self) -> None:
        """Remove this window's copy, if any."""
        recovery.delete(self.folder, self.ident)

    def pending(self) -> list[dict[str, Any]]:
        """Return copies from windows that are no longer open, newest first."""
        return recovery.pending(self.folder, self.is_window_open)

    def load(self, ident: str) -> tuple[str, dict[str, Any]]:
        """Return ``(content, data)`` for a copy."""
        return recovery.load(self.folder, ident)

    def discard(self, ident: str) -> None:
        """Delete another window's copy (Discard, or already reassigned to this one)."""
        recovery.delete(self.folder, ident)


__all__ = ["AutoRecoveryService", "Lock", "LockFactory"]
