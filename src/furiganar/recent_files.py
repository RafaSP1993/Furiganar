"""Recent file list (File → Open recent). Does not import Qt."""

import os

MAX_RECENT = 10


def _path_key(path: str) -> str:
    """Return the comparison key for a path: on Windows, C:\\A\\b.html and c:/a/B.HTML are the same file."""
    return os.path.normcase(os.path.normpath(path))


def add(items: list[str], path: str, limit: int = MAX_RECENT) -> list[str]:
    """Return the list with ``path`` first (moving it if present), capped at ``limit``."""
    key = _path_key(path)
    rest = [item for item in items if _path_key(item) != key]
    return [path, *rest][:limit]


def remove(items: list[str], path: str) -> list[str]:
    """Return the list without ``path`` (for example, because the file no longer exists)."""
    key = _path_key(path)
    return [item for item in items if _path_key(item) != key]


def clean(value: object) -> list[str]:
    """Normalize a QSettings value into a list of paths."""
    if isinstance(value, str):
        items: list[object] = [value]
    elif isinstance(value, (list, tuple)):
        items = list(value)
    else:
        items = []
    out: list[str] = []
    for item in items:
        if isinstance(item, str) and item.strip() and _path_key(item) not in map(_path_key, out):
            out.append(item)
    return out[:MAX_RECENT]
