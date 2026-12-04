"""Open and save standard HTML with <ruby> and the data in a <script> tag; no Qt."""

from __future__ import annotations

import codecs
import copy
import html as html_mod
import json
from pathlib import Path
from typing import Any

import jinja2

from .html_utils import HtmlElement, inner_html, parse_document
from .io_utils import atomic_write_text
from .log import get_logger
from .schemas import (
    ALIGNMENTS,
    DEFAULT_COLORS,
    DEFAULT_HIGHLIGHTS,
    DEFAULT_NUMBERING,
    DEFAULT_STYLES,
    EMPTY_STYLE,
    FURIGANA_MAX,
    FURIGANA_MIN,
    FURIGANA_NORMAL,
    LINE_HEIGHT_MAX,
    LINE_HEIGHT_MIN,
    NUMBER_FORMATS,
    NUMBER_POSITIONS,
    NUMBER_START_MAX,
    NUMBER_TEXT_MAX,
    SPACING_MAX,
    SPACING_MIN,
    VALID_COLOR,
    VALID_ID,
    DocumentData,
    PageNumbering,
)
from .services.css_builder import (
    DARK_BLEND,
    NUMBER_BOXES,
    NUMBER_FONT,
    NUMBER_SIZE_PX,
    NUMBER_STYLES,
    data_css,
    minimum_line_height,
)
from .texts import default_name

__all__ = [
    "ALIGNMENTS",
    "DARK_BLEND",
    "DATA_END",
    "DATA_START",
    "DEFAULT_COLORS",
    "DEFAULT_DATA",
    "DEFAULT_HIGHLIGHTS",
    "DEFAULT_NUMBERING",
    "DEFAULT_STYLES",
    "EMPTY_STYLE",
    "END",
    "FURIGANA_MAX",
    "FURIGANA_MIN",
    "FURIGANA_NORMAL",
    "LINE_HEIGHT_MAX",
    "LINE_HEIGHT_MIN",
    "NUMBER_BOXES",
    "NUMBER_FONT",
    "NUMBER_FORMATS",
    "NUMBER_POSITIONS",
    "NUMBER_SIZE_PX",
    "NUMBER_START_MAX",
    "NUMBER_STYLES",
    "NUMBER_TEXT_MAX",
    "SPACING_MAX",
    "SPACING_MIN",
    "START",
    "TEMPLATE",
    "VALID_COLOR",
    "VALID_ID",
    "DocumentError",
    "colors",
    "data_css",
    "decode",
    "formatted_number",
    "highlights",
    "import_text",
    "load",
    "minimum_line_height",
    "new_data",
    "normalize",
    "normalize_model",
    "number_text",
    "save",
    "styles",
    "text_to_html",
]

logger = get_logger(__name__)

START = '<div id="editor">'
END = "</div></body></html>"
DATA_START = '<script type="application/json" id="furiganar-datos">'
DATA_END = "</script>"

TEMPLATE = (
    """<!DOCTYPE html>
<html lang="ja"><head><meta charset="utf-8">
"""
    + DATA_START
    + "{{ data }}"
    + DATA_END
    + """
<style>
  body { font-family: "Noto Serif JP", "Yu Mincho", "Hiragino Mincho ProN", serif;
         font-size: 20px; line-height: 2.4; padding: 2rem; }
  /* 禁則処理: no line starts with 、。」, a small kana (っゃ…) or ー. */
  #editor { white-space: pre-wrap; line-break: strict; }
  /* 縦中横: 2 to 4 digits in one cell of vertical text. */
  .tcy { text-combine-upright: all; }
  /* The reading does not inherit emphasis marks or letter spacing. */
  rt { font-size: 0.5em; -webkit-text-emphasis: none; text-emphasis: none;
        letter-spacing: normal; }
  /* Emphasis marks (傍点). Without this rule, an <em> would render in italics, which
     Japanese does not use. The same rule is in editor.html: that is the view rule and
     this is the saved-document rule. */
  em.bouten { font-style: normal;
         -webkit-text-emphasis: filled sesame; text-emphasis: filled sesame;
         -webkit-text-emphasis-position: under right; text-emphasis-position: under right; }
  /* Highlighting does not change the letter color and prints: without
     print-color-adjust the browser does not paint backgrounds when printing. */
  mark { color: inherit; background: transparent;
         -webkit-print-color-adjust: exact; print-color-adjust: exact; }
  /* Page break: one line on screen; when printing, the sheet ends there and
     the break takes no space. */
  .salto { break-after: page; border-top: 1px dashed #999; margin: 1em 0; }
  @media print { .salto { border: 0; height: 0; margin: 0; } }
{{ style }}
</style></head>
<body>"""
    + START
    + "{{ content }}"
    + END
)
_TEMPLATE = jinja2.Environment(autoescape=False).from_string(TEMPLATE)


def highlights(data: dict[str, Any]) -> list[dict[str, Any]]:
    """Return the highlights from already normalized data."""
    value = data.get("resaltados", [])
    return value if isinstance(value, list) else []


def styles(data: dict[str, Any]) -> list[dict[str, Any]]:
    """Return the paragraph styles from already normalized data (Normal first)."""
    value = data.get("estilos", [])
    return value if isinstance(value, list) else []


def colors(data: dict[str, Any]) -> list[dict[str, Any]]:
    """Return the named text colors from already normalized data."""
    value = data.get("colores", [])
    return value if isinstance(value, list) else []


def normalize_model(data: Any) -> DocumentData:
    """Return the validated, normalized ``DocumentData`` Pydantic model."""
    return DocumentData.from_raw(data)


def normalize(data: Any) -> dict[str, Any]:
    """Normalize arbitrary file data into a usable dictionary."""
    return normalize_model(data).model_dump()


def formatted_number(value: int, number_format: str) -> str:
    """Return a page number as the PDF writes it: 12, １２, or 十二."""
    if number_format == "ancho":
        return "".join(chr(ord(char) + 0xFEE0) if char.isdigit() else char for char in str(value))
    if number_format == "kanji":
        return _kanji_number(value)
    return str(value)


def _kanji_number(value: int) -> str:
    """Return a number like ``counter(page, japanese-informal)``: 一 … 十 十一 … 百 … 千."""
    if value <= 0 or value > 9999:
        return str(value)
    digits = "〇一二三四五六七八九"
    out = ""
    for place, sign in ((1000, "千"), (100, "百"), (10, "十")):
        digit = value // place % 10
        if digit:
            out += (digits[digit] if digit > 1 else "") + sign
    return out + (digits[value % 10] if value % 10 else "")


def number_text(numbering: dict[str, Any], index: int, total: int) -> str:
    """Return the number text for sheet ``index`` (from 0) of a document with ``total`` sheets."""
    numbering_model = PageNumbering.from_raw(numbering)
    if not numbering_model.activa or (index == 0 and not numbering_model.primera):
        return ""
    text = formatted_number(numbering_model.inicio + index, numbering_model.formato)
    if numbering_model.total:
        text += " / " + formatted_number(total, numbering_model.formato)
    return numbering_model.prefijo + text + numbering_model.sufijo


def save(path: str, editor_html: str, data: dict[str, Any] | None = None) -> None:
    """Save editor content as a self-contained HTML file (atomic write)."""
    normalized = normalize(data)
    content = _TEMPLATE.render(
        data=_json_for_html(normalized),
        style=data_css(normalized),
        content=editor_html,
    )
    atomic_write_text(path, content, encoding="utf-8")


class DocumentError(ValueError):
    """A document error with a text key, so the view translates it (RF-43)."""

    def __init__(self, key: str) -> None:
        super().__init__(key)
        self.key = key


def load(path: str) -> tuple[str, dict[str, Any]]:
    """Return ``(editor content, document data)``."""
    text = Path(path).read_text(encoding="utf-8")
    if not text.strip():
        raise DocumentError("error.no_documento")
    doc = parse_document(text)
    editor = doc.get_element_by_id("editor", None)
    if editor is None:
        raise DocumentError("error.no_documento")
    try:
        html = inner_html(editor)
    except ValueError:
        if START not in text or END not in text:
            raise DocumentError("error.no_documento") from None
        logger.warning("HTML with invalid tags in %s: reading the content verbatim.", path)
        html = text.split(START, 1)[1].rsplit(END, 1)[0]
    return html, normalize(_data_from(doc))


def _json_for_html(data: dict[str, Any]) -> str:
    """Return JSON safe inside a <script>: no "<", which would close the tag."""
    return json.dumps(data, ensure_ascii=False).replace("<", "\\u003c")


def _data_from(doc: HtmlElement) -> Any:
    element = doc.get_element_by_id("furiganar-datos", None)
    if element is None:
        return None
    try:
        return json.loads(element.text_content())
    except ValueError:
        logger.warning("Corrupt JSON data in the document; using defaults.")
        return None


def decode(data: bytes) -> tuple[str, str]:
    """Decode bytes from a .txt into ``(text, encoding code)``; the view translates the code."""
    if data.startswith(codecs.BOM_UTF8):
        payload = data[len(codecs.BOM_UTF8):]
        try:
            return payload.decode("utf-8"), "utf-8-bom"
        except UnicodeDecodeError:
            return payload.decode("utf-8", errors="replace"), "utf-8-bom-replace"
    if data.startswith((codecs.BOM_UTF16_LE, codecs.BOM_UTF16_BE)):
        try:
            return data.decode("utf-16"), "utf-16"
        except UnicodeDecodeError:
            return data.decode("utf-16", errors="replace"), "utf-16-replace"
    try:
        return data.decode("utf-8"), "utf-8"
    except UnicodeDecodeError:
        pass
    try:
        return data.decode("cp932"), "shift-jis"
    except UnicodeDecodeError:
        return data.decode("cp932", errors="replace"), "shift-jis-replace"


def text_to_html(text: str) -> str:
    """Convert plain text to editor content: one ``<div>`` per line."""
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    if text.endswith("\n"):
        text = text[:-1]
    if not text:
        return ""
    return "".join(
        f"<div>{html_mod.escape(line, quote=False)}</div>" if line else "<div><br></div>"
        for line in text.replace("\u200b", "").split("\n")
    )


def import_text(path: str) -> tuple[str, str]:
    """Read a .txt into ``(editor content, chosen encoding)``."""
    text, encoding = decode(Path(path).read_bytes())
    return text_to_html(text), encoding


DEFAULT_DATA: dict[str, Any] = normalize({})


def new_data() -> dict[str, Any]:
    """Return data for a new document."""
    data = copy.deepcopy(DEFAULT_DATA)
    for table in ("estilos", "resaltados", "colores"):
        for row in data[table]:
            row["nombre"] = default_name(table, row["id"], row["nombre"])
    return data
