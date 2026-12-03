"""State of the open document, shared by presenters. Does not import Qt."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from .. import document


def _default_data() -> dict[str, Any]:
    """Return data for a new document: style, highlight, and color names in the UI language."""
    return document.new_data()


@dataclass
class DocumentState:
    path: Path | None = None
    dirty: bool = False
    data: dict[str, Any] = field(default_factory=_default_data)
    current_highlight: str = ""
    current_color: str = ""
    changes: int = 0
    copy_changes: int = 0
    characters: int = 0

    def __post_init__(self) -> None:
        if not self.current_highlight:
            self.current_highlight = self.data["resaltados"][0]["id"]
        if not self.current_color:
            self.current_color = self.data["colores"][0]["id"]

    def mark_modified(self) -> bool:
        """Record a change. Return True when the document was clean (the title must be repainted)."""
        self.changes += 1
        if self.dirty:
            return False
        self.dirty = True
        return True
