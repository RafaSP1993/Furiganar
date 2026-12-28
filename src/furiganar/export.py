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
    """Write plain text with Windows line breaks. ``data`` only keeps the same signature as the other exporters."""
    atomic_write_text(path, to_text(editor_html), encoding="utf-8", newline="\r\n")


def _is_page_break(element: HtmlElement) -> bool:
    """Return whether this is the page-break ``<div class="salto">``."""
    classes = element.get("class") or ""
    return "salto" in classes.split()


def _line_break(parts: list[str]) -> None:
    if parts and not parts[-1].endswith("\n"):
        parts.append("\n")


_BLOCKS = ("div", "p", "table")


def _children(element: HtmlElement, tags: tuple[str, ...]) -> list[HtmlElement]:
    return [child for child in element if tag_name(child) in tags]


def _rows(table: HtmlElement) -> list[HtmlElement]:
    """Return the table rows in order, also those inside thead, tbody and tfoot (not those of a nested table)."""
    rows: list[HtmlElement] = []
    for child in table:
        if tag_name(child) == "tr":
            rows.append(child)
        elif tag_name(child) in ("thead", "tbody", "tfoot"):
            rows.extend(_children(child, ("tr",)))
    return rows


def _cell_text(cell: HtmlElement) -> str:
    """Return a cell as one piece of text: its paragraphs and their ``<br>`` joined with a space.

    The last ``<br>`` of a paragraph is not text, as in the editor: an empty line is ``<div><br></div>``."""
    blocks = _children(cell, _BLOCKS) or [cell]
    paragraphs: list[str] = []
    for block in blocks:
        parts: list[str] = []
        if block is cell:
            for child in cell:
                _walk_text(child, parts)
                if child.tail:
                    parts.append(child.tail)
            parts.insert(0, cell.text or "")
        else:
            _walk_text(block, parts)
        text = "".join(parts)
        paragraphs.append((text[:-1] if text.endswith("\n") else text).replace("\n", " "))
    return " ".join(paragraphs)


def _walk_text(element: HtmlElement, parts: list[str], hidden: bool = False, in_break: bool = False) -> None:
    """Add the text of ``element`` to ``parts``, without its tail or its readings.

    A table gives one line per row, with a tab between cells, as in the editor."""
    if not is_element(element):
        return
    tag = tag_name(element)
    if tag == "table":
        _line_break(parts)
        for row in _rows(element):
            parts.append("\t".join(_cell_text(cell) for cell in _children(row, ("td", "th"))) + "\n")
        return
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
    """Return the counts of the document or the selection."""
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
    """Return editor HTML as plain text: one line per paragraph or ``<br>``, without furigana."""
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
