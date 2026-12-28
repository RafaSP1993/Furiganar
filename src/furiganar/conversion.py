"""Character-type conversion (文字種変換) and search normalization. Does not import Qt."""

import unicodedata
from collections.abc import Callable, Iterable, Iterator

CHARACTER_TYPES = ("hiragana", "katakana", "completo", "medio")

FULLWIDTH_SPACE = "　"
VOICED_MARK, SEMIVOICED_MARK = "゙", "゚"
STANDALONE_VOICED_MARK, STANDALONE_SEMIVOICED_MARK = "゛", "゜"

_HALFWIDTH_KATAKANA_START, _HALFWIDTH_KATAKANA_END = "ｦ", "ﾟ"
_HALFWIDTH_PUNCTUATION_START, _HALFWIDTH_PUNCTUATION_END = "｡", "･"


def _is_halfwidth_katakana(char: str) -> bool:
    return _HALFWIDTH_KATAKANA_START <= char <= _HALFWIDTH_KATAKANA_END


_TO_HALFWIDTH: dict[str, str] = {}
for _code_point in range(0xFF66, 0xFFA0):
    _halfwidth = chr(_code_point)
    _fullwidth = unicodedata.normalize("NFKC", _halfwidth)
    if len(_fullwidth) == 1 and _fullwidth not in (VOICED_MARK, SEMIVOICED_MARK):
        _TO_HALFWIDTH.setdefault(_fullwidth, _halfwidth)
for _code_point in range(0x30A1, 0x30FB):
    _char = chr(_code_point)
    _parts = unicodedata.normalize("NFD", _char)
    if len(_parts) == 2 and _parts[0] in _TO_HALFWIDTH:
        _TO_HALFWIDTH[_char] = _TO_HALFWIDTH[_parts[0]] + ("ﾞ" if _parts[1] == VOICED_MARK else "ﾟ")


def to_katakana(text: str) -> str:
    """Return the text with hiragana converted to katakana. Everything else stays the same."""
    out = []
    for char in text:
        if "ぁ" <= char <= "ゖ" or char in "ゝゞ":
            out.append(chr(ord(char) + 0x60))
        else:
            out.append(char)
    return "".join(out)


def to_hiragana(text: str) -> str:
    """Return the text with katakana converted to hiragana, including half-width katakana (ｶﾅ -> かな)."""
    out = []
    for char in _halfwidth_katakana_to_fullwidth(text):
        if "ァ" <= char <= "ヴ" or char in "ヽヾ":
            out.append(chr(ord(char) - 0x60))
        else:
            out.append(char)
    return "".join(out)


def to_fullwidth(text: str) -> str:
    """Return the text with half-width letters, digits, ASCII signs, spaces and katakana in full-width."""
    out = []
    for char in _halfwidth_katakana_to_fullwidth(text, with_punctuation=True):
        if "!" <= char <= "~":
            out.append(chr(ord(char) + 0xFEE0))
        elif char == " ":
            out.append(FULLWIDTH_SPACE)
        else:
            out.append(char)
    return "".join(out)


def to_halfwidth(text: str) -> str:
    """Return the text with full-width letters, digits, ASCII signs, spaces and katakana in half-width."""
    out: list[str] = []
    for char in text:
        if "！" <= char <= "～":
            out.append(chr(ord(char) - 0xFEE0))
        elif char == FULLWIDTH_SPACE:
            out.append(" ")
        elif char == "ー":
            out.append("ｰ" if out and _is_halfwidth_katakana(out[-1][-1]) else char)
        else:
            out.append(_TO_HALFWIDTH.get(char, char))
    return "".join(out)


_CONVERSIONS = {
    "hiragana": to_hiragana,
    "katakana": to_katakana,
    "completo": to_fullwidth,
    "medio": to_halfwidth,
}


def convert(text: str, character_type: str) -> str:
    """Return the text in a character type: ``hiragana``, ``katakana``, ``completo`` or ``medio``."""
    try:
        return _CONVERSIONS[character_type](text)
    except KeyError:
        raise ValueError(f"Unknown character type: {character_type!r}") from None


def _halfwidth_katakana_to_fullwidth(text: str, with_punctuation: bool = False) -> str:
    """Return the text with half-width katakana (and, if asked, punctuation) in full-width."""
    out: list[str] = []
    run: list[str] = []

    def flush() -> None:
        if run:
            result = unicodedata.normalize("NFKC", "".join(run))
            result = result.replace(VOICED_MARK, STANDALONE_VOICED_MARK).replace(
                SEMIVOICED_MARK, STANDALONE_SEMIVOICED_MARK
            )
            out.append(result)
            run.clear()

    for char in text:
        is_punctuation = _HALFWIDTH_PUNCTUATION_START <= char <= _HALFWIDTH_PUNCTUATION_END
        if _is_halfwidth_katakana(char) or (with_punctuation and is_punctuation):
            run.append(char)
        else:
            flush()
            out.append(char)
    flush()
    return "".join(out)


def _width_letter(char: str) -> str:
    """Return one letter without width differences."""
    if "＀" <= char <= "￯" or char == FULLWIDTH_SPACE:
        char = unicodedata.normalize("NFKC", char)
    return "".join(unicodedata.normalize("NFD", item) if "぀" <= item <= "ヿ" else item for item in char)


def _kana_letter(char: str) -> str:
    """Return one letter with katakana converted to hiragana (カ -> か, ヽ -> ゝ)."""
    if "ァ" <= char <= "ヶ" or char in "ヽヾ":
        return chr(ord(char) - 0x60)
    return char


def _range(start: int, end: int) -> Iterator[str]:
    return (chr(code_point) for code_point in range(start, end + 1))


def _table(function: Callable[[str], str], letters: Iterable[str]) -> dict[str, str]:
    return {char: function(char) for char in letters if function(char) != char}


def search_tables() -> dict[str, dict[str, str]]:
    """Return the two tables the editor uses to ignore width and kana type."""
    japanese = list(_range(0x3000, 0x30FF))
    return {
        "ancho": _table(_width_letter, japanese + list(_range(0xFF00, 0xFFEF))),
        "kana": _table(_kana_letter, japanese),
    }


_TABLES = search_tables()


def normalize_for_search(text: str, width: bool, kana: bool) -> str:
    """Return the text as search compares it with these options (same as the editor)."""
    out = []
    for char in text:
        normalized = _TABLES["ancho"].get(char, char) if width else char
        if kana:
            normalized = "".join(_TABLES["kana"].get(item, item) for item in normalized)
        out.append(normalized)
    return "".join(out)
