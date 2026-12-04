"""Grammar analysis: part-of-speech category for each word, used for coloring. Does not import Qt."""

import itertools
from collections.abc import Callable, Sequence

from . import readings
from .services.css_builder import (
    BACKGROUND_ALPHA,
    CATEGORIES,
    CATEGORY_KEYS,
    STROKE_CONTRAST,
    THEMES,
    analysis_css,
    background,
    blend,
    contrast,
    luminance,
    stroke,
    theme_color,
)

__all__ = [
    "BACKGROUND_ALPHA",
    "BY_POS1",
    "CATEGORIES",
    "CATEGORY_KEYS",
    "CONJUGABLE",
    "NOMINAL",
    "PARTICLE_ENDINGS",
    "PERSONAL_PRONOUNS",
    "STROKE_CONTRAST",
    "SUFFIX_CHANGES",
    "THEMES",
    "analysis_css",
    "analyze",
    "analyze_document",
    "background",
    "blend",
    "category",
    "contrast",
    "count",
    "luminance",
    "stroke",
    "theme_color",
]

BY_POS1 = {
    "動詞": "verbo",
    "形容詞": "adjetivo-i",
    "副詞": "adverbio",
    "連体詞": "adnominal",
    "接続詞": "conjuncion",
    "感動詞": "interjeccion",
    "助詞": "particula",
    "助動詞": "auxiliar",
}
PERSONAL_PRONOUNS = {
    "私", "わたし", "わたくし", "あたし", "僕", "ぼく", "俺", "おれ", "あなた", "貴方",
    "あんた", "君", "きみ", "彼", "かれ", "彼女", "かのじょ", "我", "われ", "我々",
    "われわれ", "誰", "だれ", "どなた", "お前", "おまえ",
}
NOMINAL = {"sustantivo", "nombre-propio", "numero", "pronombre", "demostrativo"}
SUFFIX_CHANGES = {"形状詞的": "adjetivo-na", "形容詞的": "adjetivo-i", "動詞的": "verbo"}
CONJUGABLE = {"verbo", "adjetivo-i", "adjetivo-na"}
PARTICLE_ENDINGS = {"て", "で", "ば", "たり", "だり"}


def category(token: readings.Token) -> str | None:
    """Return the category of a single word, or None when it is not colored."""
    if token.type == "名詞":
        if token.pos2 == "固有名詞":
            return "nombre-propio"
        if token.pos2 == "数詞":
            return "numero"
        if token.pos2 == "助動詞語幹":
            return "auxiliar"
        return "sustantivo"
    if token.type == "代名詞":
        personal = token.text in PERSONAL_PRONOUNS or token.base in PERSONAL_PRONOUNS
        return "pronombre" if personal else "demostrativo"
    if token.type == "形状詞":
        return "auxiliar" if token.pos2 == "助動詞語幹" else "adjetivo-na"
    return BY_POS1.get(token.type)


def _is_ending(token: readings.Token, previous: readings.Token) -> bool:
    """Return whether ``token`` continues the previous word's conjugation (食べ + ます, 高く + ない)."""
    if category(token) == "auxiliar":
        return True
    if token.type == "助詞":
        return token.pos2 == "接続助詞" and token.text in PARTICLE_ENDINGS
    if token.type == "形容詞" and token.base in ("ない", "無い"):
        return True
    return token.type in ("動詞", "形容詞") and token.pos2 == "非自立可能" and previous.text in ("て", "で")


def analyze(
    text: str,
    endings: bool = True,
    analyzer: Callable[[str], list[readings.Token]] | None = None,
) -> list[tuple[int, int, str]]:
    """Return ``(start, end, category)`` spans for one line, in Python positions."""
    tokens = (analyzer or readings.tokens)(text)
    groups: list[tuple[int, int, str]] = []
    prefix: int | None = None
    for index, token in enumerate(tokens):
        start, end = token.start, token.start + len(token.text)
        previous = tokens[index - 1] if index else None
        attached = groups[-1] if groups and groups[-1][1] == start and previous is not None else None
        if attached is not None and previous is not None:
            new_category, merge = _merge(attached[2], token, previous, endings)
            if merge:
                groups[-1] = (attached[0], end, new_category)
                continue
            if new_category != attached[2]:
                groups[-1] = (attached[0], attached[1], new_category)
        if token.type == "接頭辞":
            prefix = start
            continue
        cat = category(token)
        if cat is None and token.type == "接尾辞":
            cat = SUFFIX_CHANGES.get(token.pos2, "sustantivo")
        if cat is not None:
            attached_to_prefix = (
                prefix is not None
                and previous is not None
                and previous.start == prefix
                and prefix + len(previous.text) == start
            )
            groups.append((prefix if attached_to_prefix and prefix is not None else start, end, cat))
        prefix = None
    return groups


def _merge(cat: str, token: readings.Token, previous: readings.Token, endings: bool) -> tuple[str, bool]:
    """Return ``(resulting category for the previous group, whether token joins the group)``."""
    if cat in NOMINAL and token.type == "接尾辞":
        return SUFFIX_CHANGES.get(token.pos2, cat), True
    if (
        cat in NOMINAL
        and previous.type == "名詞"
        and previous.pos3 == "サ変可能"
        and token.type == "動詞"
        and token.base in ("する", "為る")
    ):
        return "verbo", True
    if (
        cat in NOMINAL
        and previous.type == "名詞"
        and previous.pos3 == "形状詞可能"
        and token.type == "助動詞"
        and token.text == "な"
    ):
        return "adjetivo-na", endings
    if endings and cat in CONJUGABLE and _is_ending(token, previous):
        return cat, True
    return cat, False


def analyze_document(
    text: str,
    breaks: Sequence[int] = (),
    endings: bool = True,
    analyzer: Callable[[str], list[readings.Token]] | None = None,
) -> list[list[int | str]]:
    """Return ``[start, end, category]`` spans for the editor's visible text."""
    utf16 = [0]
    for char in text:
        utf16.append(utf16[-1] + (2 if ord(char) > 0xFFFF else 1))
    to_python = {value: index for index, value in enumerate(utf16)}
    boundaries = sorted({0, len(text), *(to_python[value] for value in breaks if value in to_python)})
    out: list[list[int | str]] = []
    for start, end in itertools.pairwise(boundaries):
        for span_start, span_end, cat in analyze(text[start:end], endings, analyzer):
            out.append([utf16[start + span_start], utf16[start + span_end], cat])
    return out


def count(spans: Sequence[tuple[int, int, str] | Sequence[int | str]]) -> dict[str, int]:
    """Return how many words there are of each category (all keys, even when zero)."""
    out = dict.fromkeys(CATEGORY_KEYS, 0)
    for _start, _end, cat in spans:
        key = str(cat)
        out[key] = out.get(key, 0) + 1
    return out
