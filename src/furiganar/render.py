"""HTML with <ruby> from segments, and furigana for an editor HTML fragment. Does not import Qt."""

import re
import unicodedata
from collections.abc import Callable
from html import escape

from .html_utils import (
    HtmlElement,
    is_element,
    new_element,
    node_html,
    parse_fragment,
    tag_name,
    tags_well_formed,
)
from .log import get_logger
from .readings import Segment, add_furigana, has_kanji, kanji_chunks, kata_to_hira

logger = get_logger(__name__)


def to_html(segments: list[Segment]) -> str:
    out = []
    for segment in segments:
        text = escape(segment.text, quote=False)
        if segment.ruby:
            out.append(f"<ruby>{text}<rt>{escape(segment.ruby, quote=False)}</rt></ruby>")
        else:
            out.append(text)
    return "".join(out)


def ruby_html(base: str, reading: str) -> str:
    """Return the HTML of a word with a manual reading. An empty reading means no furigana."""
    reading = reading.strip()
    if not reading:
        return escape(base, quote=False)
    return to_html([Segment(base, reading)])


def text_furigana(
    text: str, analyze: Callable[[str], list[Segment]] = add_furigana
) -> str | None:
    """Return HTML with furigana for new text, or None when there is nothing to add."""
    segments = analyze(text)
    if not any(segment.ruby for segment in segments):
        return None
    return to_html(segments)


def _normal_form(text: str) -> str:
    """Return the text to compare: in hiragana and with one width (３ -> 3, ｶ -> か)."""
    return kata_to_hira(unicodedata.normalize("NFKC", text))


_KANA_ONLY = re.compile(r"[ぁ-ゖー]+")


def align_kana(text: str, kana: str) -> list[Segment] | None:
    """Return segments with the IME kana over each kanji chunk, or None when the split is not clear."""
    kana = _normal_form(kana)
    chunks = kanji_chunks(text)
    if not kana or not any(has_kanji(chunk) for chunk in chunks):
        return None

    def pattern(group: str) -> str:
        return "".join(
            group if has_kanji(chunk) else f"({re.escape(_normal_form(chunk))})" for chunk in chunks
        )

    shortest = re.fullmatch(pattern("(.+?)"), kana)
    longest = re.fullmatch(pattern("(.+)"), kana)
    if not shortest or not longest or shortest.groups() != longest.groups():
        return None
    segments = []
    for chunk, group in zip(chunks, shortest.groups(), strict=True):
        if not has_kanji(chunk):
            segments.append(Segment(chunk))
        elif _KANA_ONLY.fullmatch(group):
            segments.append(Segment(chunk, group))
        else:
            return None
    return segments


def ime_furigana(
    text: str, kana: str | None, analyze: Callable[[str], list[Segment]] = add_furigana
) -> str | None:
    """Return HTML with furigana for text confirmed in the IME, or None when there is nothing to add."""
    segments = analyze(text)
    aligned = align_kana(text, kana) if kana else None
    if aligned:
        reading = "".join(_normal_form(segment.ruby or segment.text) for segment in segments)
        if kana and not reading.startswith(_normal_form(kana)):
            segments = aligned
    if not any(segment.ruby for segment in segments):
        return None
    return to_html(segments)


def _furiganized_text(text: str, analyze: Callable[[str], list[Segment]]) -> str:
    if not has_kanji(text):
        return escape(text, quote=False)
    return to_html(analyze(text))


def _furiganize_children(element: HtmlElement, analyze: Callable[[str], list[Segment]]) -> str:
    """Return the inside of ``element``, with furigana on the text outside a <ruby>."""
    parts = [_furiganized_text(element.text, analyze) if element.text else ""]
    for child in element:
        parts.append(_furiganize_element(child, analyze))
        if child.tail:
            parts.append(_furiganized_text(child.tail, analyze))
    return "".join(parts)


def _furiganize_element(element: HtmlElement, analyze: Callable[[str], list[Segment]]) -> str:
    """Return the HTML of ``element`` without its tail, with furigana on the text outside a <ruby>."""
    if not is_element(element) or tag_name(element) in ("ruby", "script", "style"):
        return node_html(element)
    clone = new_element(element.tag, dict(element.attrib))
    empty = node_html(clone)
    inside = _furiganize_children(element, analyze)
    closing = f"</{element.tag}>"
    if empty.endswith(closing):
        return empty[: -len(closing)] + inside + closing
    return empty + inside


def furiganize_html(
    html: str, analyze: Callable[[str], list[Segment]] = add_furigana
) -> str:
    """Return an editor HTML fragment with furigana. A fragment with errors stays the same."""
    if not html:
        return ""
    if not tags_well_formed(html):
        logger.warning("Could not add furigana to an HTML fragment with badly written tags.")
        return html
    try:
        return _furiganize_children(parse_fragment(html), analyze)
    except ValueError as err:
        logger.warning("Could not add furigana to an HTML fragment: %s", err)
        return html
