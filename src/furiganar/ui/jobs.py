"""Background jobs on other threads. Their results return to the window thread by signal."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from PySide6.QtCore import QObject, QRunnable, QThreadPool, Signal, Slot

from ..log import get_logger

logger = get_logger(__name__)


class _Signals(QObject):
    """The signals of one job, because a QRunnable cannot have its own."""

    finished = Signal(str, int, object)
    failed = Signal(str, int, object)


class _Job(QRunnable):
    """One function that runs in the background and sends its result or its error."""

    def __init__(self, key: str, turn: int, function: Callable[[], Any], signals: _Signals) -> None:
        super().__init__()
        self.key, self.turn, self.function, self.signals = key, turn, function, signals

    def run(self) -> None:
        try:
            result = self.function()
        except Exception as err:
            self.signals.failed.emit(self.key, self.turn, err)
        else:
            self.signals.finished.emit(self.key, self.turn, result)


class Jobs(QObject):
    """Runs functions in the background. Only the latest job of each key gives a result."""

    def __init__(self, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self._pool = QThreadPool(self)
        self._turns: dict[str, int] = {}
        self._pending: dict[tuple[str, int], tuple[Callable[[Any], None], Callable[[Exception], None],
                                                       _Signals]] = {}

    def run_job(
        self,
        key: str,
        function: Callable[[], Any],
        on_done: Callable[[Any], None],
        on_error: Callable[[Exception], None],
    ) -> int:
        """Run ``function`` in the background and return its turn. Then call ``on_done`` or ``on_error``."""
        turn = self._turns.get(key, 0) + 1
        self._turns[key] = turn
        signals = _Signals()
        signals.finished.connect(self._on_done)
        signals.failed.connect(self._on_error)
        self._pending[(key, turn)] = (on_done, on_error, signals)
        self._pool.start(_Job(key, turn, function, signals))
        return turn

    def discard_job(self, key: str) -> bool:
        """Ignore the results of the jobs of ``key``. Return whether there were any."""
        had_job = self.is_busy(key)
        self._turns[key] = self._turns.get(key, 0) + 1
        for pending_key in [pending_key for pending_key in self._pending if pending_key[0] == key]:
            del self._pending[pending_key]
        return had_job

    def is_busy(self, key: str) -> bool:
        """Return whether a job of ``key`` has not given its result yet."""
        return any(pending_key == key for pending_key, _turn in self._pending)

    def wait_for_done(self, ms: int = 3000) -> bool:
        """Wait for the running jobs, up to ``ms``. Return whether they all ended."""
        return bool(self._pool.waitForDone(ms))

    def _collect(self, key: str, turn: int) -> tuple[Callable[[Any], None], Callable[[Exception], None]] | None:
        pending = self._pending.pop((key, turn), None)
        if pending is None or turn != self._turns.get(key):
            if pending is not None:
                logger.debug("Discarded result from %s (turn %d): a newer one exists.", key, turn)
            return None
        return pending[0], pending[1]

    @Slot(str, int, object)
    def _on_done(self, key: str, turn: int, result: object) -> None:
        collected = self._collect(key, turn)
        if collected:
            collected[0](result)

    @Slot(str, int, object)
    def _on_error(self, key: str, turn: int, error: object) -> None:
        collected = self._collect(key, turn)
        if collected:
            collected[1](error if isinstance(error, Exception) else RuntimeError(str(error)))
