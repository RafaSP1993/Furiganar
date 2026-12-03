"""Personal dictionary: fixed readings chosen by the user (names, unusual readings…)."""

import json
from pathlib import Path

from . import readings
from .io_utils import atomic_write_text
from .log import get_logger
from .readings import PersonalDictionaryService, kata_to_hira

__all__ = ["PersonalDictionaryService", "activate", "clean", "load", "save"]

logger = get_logger(__name__)


def clean(entries: dict[str, str]) -> dict[str, str]:
    """Strip whitespace, drop empty entries, and convert readings to hiragana."""
    out: dict[str, str] = {}
    for word, reading in entries.items():
        word, reading = word.strip(), kata_to_hira(reading.strip())
        if word and reading:
            out[word] = reading
    return out


def load(path: Path) -> dict[str, str]:
    """Return saved entries, or ``{}`` when the file is missing or corrupt."""
    if not path.exists():
        return {}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as err:
        logger.warning("Could not read personal dictionary %s: %s", path, err)
        return {}
    if not isinstance(data, dict):
        logger.warning("Invalid personal dictionary format in %s: expected a JSON object.", path)
        return {}
    return clean({k: v for k, v in data.items() if isinstance(k, str) and isinstance(v, str)})


def save(path: Path, entries: dict[str, str]) -> None:
    """Write ``entries`` to ``path`` as sorted JSON."""
    text = json.dumps(dict(sorted(clean(entries).items())), ensure_ascii=False, indent=1)
    atomic_write_text(path, text + "\n", encoding="utf-8")


def activate(entries: dict[str, str]) -> None:
    """Make automatic furigana use these entries."""
    readings.personal_dictionary().update(entries)
