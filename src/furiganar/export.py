"""Export to standalone HTML and plain text. Does not import Qt."""

from __future__ import annotations

from typing import Any

from . import document
from .html_utils import HtmlElement, is_element, parse_fragment, tag_name
from .io_utils import atomic_write_text


def export_html(path: str, editor_html: str, data: dict[str, Any] | None = None) -> None:
    """Write a standalone copy of the document (same format as Save)."""
    document.save(path, editor_html, data)


def export_text(path: str, editor_html: str, data: dict[str, Any] | None = None) -> None:
    """Write plain text with Windows line breaks (RF-21.3); ``data`` keeps every exporter signature equal."""
    atomic_write_text(path, to_text(editor_html), encoding="utf-8", newline="\r\n")


def _is_page_break(element: HtmlElement) -> bool:
    """Return whether this is the page-break ``<div class="salto">``."""
    classes = element.get("class") or ""
    return "salto" in classes.split()


def _line_break(parts: list[str]) -> None:
    if parts and not parts[-1].endswith("\n"):
        parts.append("\n")


def _walk_text(element: HtmlElement, parts: list[str], hidden: bool = False, in_break: bool = False) -> None:
    """Collect ``element``'s text (without its tail), excluding readings."""
    if not is_element(element):
        return
    tag = tag_name(element)
    if tag in ("div", "p"):
        _line_break(parts)
        in_break = in_break or (tag == "div" and _is_page_break(element))
    elif in_break:
        pass
    elif tag in ("rt", "rp"):
        hidden = True
    elif tag == "br":
        parts.append("\n")
    visible = not hidden and not in_break
    if element.text and visible:
        parts.append(element.text)
    for child in element:
        _walk_text(child, parts, hidden, in_break)
        if child.tail and visible:
            parts.append(child.tail)
    if tag in ("div", "p"):
        _line_break(parts)


ANCHOR = "\u200b"
CELLS_400, LINES_400 = 20, 20


def count_characters(editor_html: str) -> int:
    """Return the character count (文字数): no readings, spaces, or line breaks."""
    return sum(1 for char in to_text(editor_html) if not char.isspace() and char != ANCHOR)


def statistics(editor_html: str) -> dict[str, int]:
    """Return document or selection counts."""
    lines = to_text(editor_html).replace(ANCHOR, "").split("\n")
    if lines and lines[-1] == "":
        lines.pop()
    with_spaces = sum(len(line) for line in lines)
    rows = sum(max(1, -(-len(line) // CELLS_400)) for line in lines)
    return {
        "caracteres": sum(1 for line in lines for char in line if not char.isspace()),
        "caracteres_con_espacios": with_spaces,
        "parrafos": sum(1 for line in lines if line.strip()),
        "lineas_400": rows,
        "paginas_400": -(-rows // LINES_400),
    }


def to_text(editor_html: str) -> str:
    """Convert editor HTML to plain text: no furigana, one line per line."""
    if not editor_html:
        return ""
    body = parse_fragment(editor_html)
    parts: list[str] = [body.text] if body.text else []
    for node in body:
        _walk_text(node, parts)
        if node.tail:
            parts.append(node.tail)
    text = "".join(parts).rstrip("\n")
    return text + "\n" if text else ""
