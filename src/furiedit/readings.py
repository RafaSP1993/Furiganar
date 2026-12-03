"""Automatic readings: morphological analysis and okurigana alignment. Does not import Qt."""

import re
import threading
import unicodedata
from dataclasses import dataclass, replace
from typing import Any

from . import model

Neighbors = tuple[list["Token"], list[int], list[int]]

_KANJI = re.compile(r"[㐀-䶿一-鿿々〆ヶ]")
_CHUNKS = re.compile(r"[㐀-䶿一-鿿々〆ヶ]+|[^㐀-䶿一-鿿々〆ヶ]+")

PREFERRED_READINGS = {
    "日本": "ニホン",
    "私": "ワタシ",
}
NO_PREFERENCE = {
    "日本": ("銀行", "放送", "郵便", "武道館"),
}
ALTERNATIVE_READINGS = {
    "日本": ["にほん", "にっぽん"],
    "私": ["わたし", "わたくし"],
    "辛": ["から", "つら"],
    "今日": ["きょう", "こんにち"],
    "人気": ["にんき", "ひとけ"],
    "生物": ["せいぶつ", "なまもの"],
    "上手": ["じょうず", "うま"],
    "下手": ["へた", "しも"],
    "明日": ["あした", "あす", "みょうにち"],
    "昨日": ["きのう", "さくじつ"],
    "大人": ["おとな", "たいじん"],
    "行": ["い", "おこな"],
    "生": ["なま", "い", "う", "せい"],
}
COUNTERS = {
    "日": "にち", "月": "がつ", "年": "ねん", "時": "じ", "分": "ふん", "人": "にん", "歳": "さい",
    "回": "かい", "円": "えん", "個": "こ", "枚": "まい", "台": "だい", "冊": "さつ", "度": "ど",
}
NUMBER_READINGS = {
    "日": {2: "ふつか", 3: "みっか", 4: "よっか", 5: "いつか", 6: "むいか", 7: "なのか",
           8: "ようか", 9: "ここのか", 10: "とおか", 14: "じゅうよっか", 20: "はつか",
           24: "にじゅうよっか"},
    "人": {1: "ひとり", 2: "ふたり"},
    "歳": {20: "はたち"},
}
NO_NUMBER_READING = {"人": ("前",), "歳": ("代",)}
COUNTER_SUFFIXES = {"間": "かん", "中": "じゅう", "目": "め", "前": "まえ", "後": "ご", "分": "ぶん", "代": "だい"}
SUFFIX_ONLY_AFTER = {"中": ("日", "年")}
_FRACTION = re.compile(r"の[0-9０-９一二三四五六七八九十百千]")
_PUN_DIGITS = set("134680")
_DIGITS = "0-9０-９"
_WITH_COUNTER = re.compile(
    rf"([{_DIGITS}]*)({'|'.join(COUNTERS)})({'|'.join(COUNTER_SUFFIXES)})?"
)
_TRAILING_DIGITS = re.compile(rf"[{_DIGITS}]*$")


@dataclass
class Segment:
    text: str
    ruby: str | None = None


def has_kanji(text: str) -> bool:
    return bool(_KANJI.search(text))


def kanji_chunks(text: str) -> list[str]:
    """Split text into alternating kanji and non-kanji chunks."""
    return _CHUNKS.findall(text)


def kata_to_hira(text: str) -> str:
    """Convert katakana to hiragana (ァ..ヶ are 0x60 above ぁ..ゖ); leave the rest unchanged."""
    return "".join(chr(ord(char) - 0x60) if "ァ" <= char <= "ヶ" else char for char in text)


def split_okurigana(surface: str, reading: str) -> list[tuple[str, str | None]]:
    """Distribute a reading across the kanji chunks of a word."""
    reading = kata_to_hira(reading)
    if not has_kanji(surface):
        return [(surface, None)]
    chunks = kanji_chunks(surface)
    pattern = "".join(
        "(.+?)" if has_kanji(chunk) else f"({re.escape(kata_to_hira(chunk))})" for chunk in chunks
    )
    match = re.fullmatch(pattern, reading)
    if not match:
        return [(surface, reading)]
    return [(chunk, group if has_kanji(chunk) else None) for chunk, group in zip(chunks, match.groups(), strict=True)]


@dataclass
class Token:
    """A word as MeCab splits it."""

    start: int
    text: str
    reading: str | None
    base: str
    type: str
    pos2: str = ""
    pos3: str = ""


def _field(word: Any, name: str) -> str | None:
    value = getattr(word.feature, name, None)
    return str(value) if value and value != "*" else None


class PersonalDictionaryService:
    """Active personal dictionary ``{word: reading}`` with its regex precompiled."""

    def __init__(self, entries: dict[str, str] | None = None) -> None:
        self._state: tuple[dict[str, str], re.Pattern[str] | None] = ({}, None)
        if entries:
            self.update(entries)

    @property
    def entries(self) -> dict[str, str]:
        """Copy of the active entries (hiragana, no empties)."""
        return dict(self._state[0])

    def update(self, entries: dict[str, str]) -> None:
        """Replace entries and compile the regex (longest words first)."""
        cleaned: dict[str, str] = {}
        for word, reading in entries.items():
            word, reading = word.strip(), kata_to_hira(reading.strip())
            if word and reading:
                cleaned[word] = reading
        pattern = (
            re.compile("|".join(re.escape(word) for word in sorted(cleaned, key=len, reverse=True)))
            if cleaned
            else None
        )
        self._state = (cleaned, pattern)

    def get(self, word: str, default: str = "") -> str:
        """Return the personal reading of ``word``, or ``default`` when absent."""
        return self._state[0].get(word, default)

    def split(self, text: str) -> list[tuple[int, int, str | None]]:
        """Return ``(start, end, reading)`` chunks; personal-dictionary chunks carry their reading."""
        entries, pattern = self._state
        if not pattern:
            return [(0, len(text), None)]
        out: list[tuple[int, int, str | None]] = []
        pos = 0
        for match in pattern.finditer(text):
            if match.start() > pos:
                out.append((pos, match.start(), None))
            out.append((match.start(), match.end(), entries[match.group()]))
            pos = match.end()
        if pos < len(text):
            out.append((pos, len(text), None))
        return out


class ReadingAnalyzer:
    """Injectable morphological analysis (MeCab) and furigana assignment service."""

    def __init__(
        self,
        model_provider: model.ReadingModelProvider | None = None,
        dictionary: PersonalDictionaryService | None = None,
        tagger: Any = None,
    ) -> None:
        self._model_provider = model_provider or model._default_provider
        self._dictionary = dictionary or _default_dictionary
        self._tagger = tagger
        self._tagger_lock = threading.Lock()

    @property
    def dictionary(self) -> PersonalDictionaryService:
        return self._dictionary

    @property
    def model_provider(self) -> model.ReadingModelProvider:
        return self._model_provider

    def tokens(self, text: str) -> list[Token]:
        """Analyze ``text`` with MeCab (fugashi + unidic-lite), thread-safely."""
        with self._tagger_lock:
            if self._tagger is None:
                import fugashi

                self._tagger = fugashi.Tagger()
            words = list(self._tagger(text))
        out: list[Token] = []
        pos = 0
        for word in words:
            surface = word.surface
            start = text.find(surface, pos)
            pos = start + len(surface)
            base = _field(word, "orthBase") or (_field(word, "lemma") or surface).split("-")[0]
            out.append(Token(
                start, surface, _field(word, "kana"), base, _field(word, "pos1") or "",
                _field(word, "pos2") or "", _field(word, "pos3") or "",
            ))
        return out

    def _tokenize(self, text: str) -> list[Token]:
        if self is _default_analyzer:
            return tokens(text)
        return self.tokens(text)

    def add_furigana(self, text: str, use_model: bool = True) -> list[Segment]:
        """Analyze ``text`` and return segments with readings over kanji."""
        segments: list[Segment] = []
        for start, end, fixed in self._dictionary.split(text):
            if fixed is not None:
                segments += [Segment(t, r) for t, r in split_okurigana(text[start:end], fixed)]
            else:
                segments += self._analyze(text, start, end, use_model)
        return _join(segments)

    def _analyze(
        self, text: str, start: int, end: int, use_model: bool, neighbors: Neighbors | None = None
    ) -> list[Segment]:
        chunk = text[start:end]
        tokens_list = self._tokenize(chunk)
        if use_model and neighbors is None:
            neighbors = _neighbors(tokens_list, start)
        segments: list[Segment] = []
        pos = 0
        previous_counter = ""
        for index, token in enumerate(tokens_list):
            if token.start > pos:
                segments.append(Segment(chunk[pos:token.start]))
                previous_counter = ""
            pos = token.start + len(token.text)
            handled = _counter(token, chunk, segments)
            if handled == "reanalyze":
                return segments + self._analyze(text, start + pos, end, use_model, neighbors)
            if handled:
                previous_counter = handled
                continue
            if previous_counter and _is_suffix(token.text, previous_counter):
                segments.append(Segment(token.text, COUNTER_SUFFIXES[token.text]))
                previous_counter = ""
                continue
            previous_counter = ""
            following = tokens_list[index + 1].text if index + 1 < len(tokens_list) else ""
            reading = _preferred(token.text, following) or token.reading
            if reading and has_kanji(token.text):
                parts = split_okurigana(token.text, reading)
                if use_model and neighbors is not None:
                    parts = self._with_model(token, parts, text, start + token.start, neighbors)
                segments += [Segment(t, r) for t, r in parts]
            else:
                segments.append(Segment(token.text))
        if pos < len(chunk):
            segments.append(Segment(chunk[pos:]))
        return segments

    def _with_model(
        self,
        token: Token,
        parts: list[tuple[str, str | None]],
        text: str,
        start: int,
        neighbors: Neighbors,
    ) -> list[tuple[str, str | None]]:
        reading_model = self._model_provider.get()
        if reading_model is None:
            return parts
        tokens_list, starts, ends = neighbors
        out: list[tuple[str, str | None]] = []
        pos = start
        for surface, reading in parts:
            if reading and not model.is_blocked(token.type, surface, PREFERRED_READINGS):
                chunk = model.canonical(surface)
                if chunk in reading_model.lexicon:
                    reading = reading_model.decide(
                        chunk, reading, model.mecab_context(tokens_list, text, pos, pos + len(surface), starts, ends)
                    )
            out.append((surface, reading))
            pos += len(surface)
        return out

    def candidate_readings(self, base: str, current: str = "") -> list[str]:
        """Readings to offer in F2: current, personal, known, and model lexicon."""
        reading_model = self._model_provider.get()
        candidates = [current, self._dictionary.get(base)]
        candidates += ALTERNATIVE_READINGS.get(base, []) + (reading_model.readings(base) if reading_model else [])
        seen: set[str] = set()
        out: list[str] = []
        for candidate in candidates:
            if candidate and candidate not in seen:
                seen.add(candidate)
                out.append(candidate)
        return out


_default_dictionary = PersonalDictionaryService()
_default_analyzer = ReadingAnalyzer(model._default_provider, _default_dictionary)


def analyzer() -> ReadingAnalyzer:
    """Return the app analyzer (used by this module's functions)."""
    return _default_analyzer


def personal_dictionary() -> PersonalDictionaryService:
    """Return the app's active personal dictionary."""
    return _default_analyzer.dictionary


def tokens(text: str) -> list[Token]:
    """Analyze ``text`` with MeCab (fugashi + unidic-lite)."""
    return _default_analyzer.tokens(text)


def counter_reading(number: str, counter: str, before: str, after: str) -> tuple[str, bool]:
    """Return the reading of a counter after a number in digits."""
    if counter == "分":
        if _FRACTION.match(after):
            return "ぶん", False
        digit = unicodedata.normalize("NFKC", number)[-1]
        return ("ぷん" if digit in _PUN_DIGITS else "ふん"), False
    general = (COUNTERS[counter], False)
    if before[-1:] in (".", "．", ",", "，") or after.startswith(NO_NUMBER_READING.get(counter, ())):
        return general
    value = int(unicodedata.normalize("NFKC", number))
    if counter == "日" and value == 1:
        return ("ついたち" if before.endswith("月") else "いちにち"), True
    special = NUMBER_READINGS.get(counter, {}).get(value)
    return (special, True) if special else general


def add_furigana(text: str, use_model: bool = True) -> list[Segment]:
    """Analyze ``text`` and return segments with readings over kanji."""
    return _default_analyzer.add_furigana(text, use_model=use_model)


def _split_by_dictionary(text: str) -> list[tuple[int, int, str | None]]:
    """Return ``(start, end, reading)`` chunks; personal-dictionary chunks carry their reading."""
    return personal_dictionary().split(text)


def _neighbors(tokens_list: list[Token], start: int) -> Neighbors:
    """Return tokens positioned in the full text plus their starts and ends, for the model."""
    positioned = tokens_list if start == 0 else [replace(token, start=token.start + start) for token in tokens_list]
    return positioned, [token.start for token in positioned], [token.start + len(token.text) for token in positioned]


def _is_suffix(text: str, counter: str) -> bool:
    """Return whether ``text`` is a counter suffix that may follow ``counter`` (中 only after 日 and 年)."""
    return text in COUNTER_SUFFIXES and counter in SUFFIX_ONLY_AFTER.get(text, (counter,))


def _counter(token: Token, chunk: str, segments: list[Segment]) -> str:
    """If ``token`` is a counter after digits, append its segments and return the counter."""
    match = _WITH_COUNTER.fullmatch(token.text)
    if not match:
        return ""
    digits_in_token, counter, suffix = match.group(1), match.group(2), match.group(3) or ""
    if suffix and not _is_suffix(suffix, counter):
        return ""
    digits_match = _TRAILING_DIGITS.search(chunk, 0, token.start)
    previous_digits = digits_match.group() if digits_match else ""
    number = previous_digits + digits_in_token
    if not number:
        return ""
    number_start = token.start - len(previous_digits)
    after = suffix + chunk[token.start + len(token.text):]
    reading, over_number = counter_reading(number, counter, chunk[:number_start], after)
    result = "reanalyze" if suffix else counter
    if over_number:
        trimmed = _without_tail(segments, previous_digits)
        if trimmed is not None:
            segments[:] = [*trimmed, Segment(previous_digits + digits_in_token + counter, reading)]
            if suffix:
                segments.append(Segment(suffix, COUNTER_SUFFIXES[suffix]))
            return result
        reading = COUNTERS[counter]
    if digits_in_token:
        segments.append(Segment(digits_in_token))
    segments.append(Segment(counter, reading))
    if suffix:
        segments.append(Segment(suffix, COUNTER_SUFFIXES[suffix]))
    return result


def _without_tail(segments: list[Segment], text: str) -> list[Segment] | None:
    """Return segments with ``text`` removed from the end, or None if it does not end that way."""
    out = list(segments)
    while text:
        if not out or out[-1].ruby:
            return None
        last = out.pop().text
        common = min(len(text), len(last))
        if not common or last[len(last) - common:] != text[len(text) - common:]:
            return None
        if common < len(last):
            out.append(Segment(last[:-common]))
        text = text[:-common]
    return out


def _preferred(word: str, following: str) -> str | None:
    if following.startswith(NO_PREFERENCE.get(word, ())):
        return None
    return PREFERRED_READINGS.get(word)


def candidate_readings(base: str, current: str = "") -> list[str]:
    """Readings to offer in F2: current, personal, known, and model lexicon."""
    return _default_analyzer.candidate_readings(base, current)


def _join(segments: list[Segment]) -> list[Segment]:
    """Join adjacent segments without furigana (cleaner HTML)."""
    out: list[Segment] = []
    for segment in segments:
        if out and segment.ruby is None and out[-1].ruby is None:
            out[-1] = Segment(out[-1].text + segment.text)
        else:
            out.append(segment)
    return out
