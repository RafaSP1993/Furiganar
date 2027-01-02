"""Automatic readings: MeCab analysis, reading model and okurigana alignment. Does not import Qt."""

import re
import threading
import unicodedata
from collections.abc import Mapping
from dataclasses import dataclass, field, replace
from typing import Any

from . import model
from .joined_words import Piece, spans

Neighbors = tuple[list["Token"], list[int], list[int]]

_KANJI = re.compile(r"[㐀-䶿一-鿿々〆ヶ]")
_HIRAGANA = re.compile(r"[ぁ-ゖ]+")
_CHUNKS = re.compile(r"[㐀-䶿一-鿿々〆ヶ]+|[^㐀-䶿一-鿿々〆ヶ]+")

PREFERRED_READINGS = {
    "日本": "ニホン",
    "私": "ワタシ",
    "温い": "ヌルイ",
    "怠い": "ダルイ",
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
COUNTER_SUFFIXES = {
    "間": "かん", "中": "じゅう", "目": "め", "前": "まえ", "後": "ご", "分": "ぶん", "代": "だい",
    "頃": "ごろ",
}
SUFFIX_ONLY_AFTER = {"中": ("日", "年")}
_FRACTION = re.compile(r"の[0-9０-９一二三四五六七八九十百千]")
_PUN_DIGITS = set("134680")
_DIGITS = "0-9０-９"
_WITH_COUNTER = re.compile(
    rf"([{_DIGITS}]*)({'|'.join(COUNTERS)})({'|'.join(COUNTER_SUFFIXES)})?"
)
_TRAILING_DIGITS = re.compile(rf"[{_DIGITS}]*$")

DICTIONARY_PATHS = 10
KANJI_NUMBERS = {model.to_kanji(value): value for value in range(1, 10000)}
_KANJI_NUMERALS = set("一二三四五六七八九十百千")
_NUMBER_CHARS = set("0123456789０１２３４５６７８９〇一二三四五六七八九十百千万億兆")
_UNITS = {1: "いち", 2: "に", 3: "さん", 4: "よん", 5: "ご", 6: "ろく", 7: "なな", 8: "はち", 9: "きゅう"}
HUNDREDS = {
    1: "ひゃく", 2: "にひゃく", 3: "さんびゃく", 4: "よんひゃく", 5: "ごひゃく",
    6: "ろっぴゃく", 7: "ななひゃく", 8: "はっぴゃく", 9: "きゅうひゃく",
}
THOUSANDS = {
    1: "せん", 2: "にせん", 3: "さんぜん", 4: "よんせん", 5: "ごせん",
    6: "ろくせん", 7: "ななせん", 8: "はっせん", 9: "きゅうせん",
}
UNIT_BEFORE_COUNTER = {
    4: {"時": "よ", "人": "よ", "年": "よ", "円": "よ", "月": "し"},
    7: {"時": "しち", "月": "しち", "日": "しち"},
    9: {"時": "く", "月": "く", "日": "く"},
}
GEMINATION = {
    "分": ("一", "六", "八", "十", "百"),
    "回": ("一", "六", "八", "十", "百"),
    "個": ("一", "六", "八", "十", "百"),
    "冊": ("一", "八", "十"),
    "歳": ("一", "八", "十"),
}


@dataclass
class Segment:
    """A piece of text with its reading, or None without furigana."""

    text: str
    ruby: str | None = None
    # The reading of the first pass, when the model has changed it.
    first: str | None = field(default=None, compare=False, repr=False)


def has_kanji(text: str) -> bool:
    return bool(_KANJI.search(text))


def kanji_chunks(text: str) -> list[str]:
    """Return the text split into alternating kanji and non-kanji chunks."""
    return _CHUNKS.findall(text)


def kata_to_hira(text: str) -> str:
    """Return the text with katakana converted to hiragana (ァ..ヶ are 0x60 above ぁ..ゖ)."""
    return "".join(chr(ord(char) - 0x60) if "ァ" <= char <= "ヶ" else char for char in text)


def split_okurigana(surface: str, reading: str) -> list[tuple[str, str | None]]:
    """Return the chunks of a word as ``(text, reading)``, with a reading only over kanji."""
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
    pos4: str = ""


def _field(word: Any, name: str) -> str | None:
    value = getattr(word.feature, name, None)
    return str(value) if value and value != "*" else None


def _kana(word: Any) -> str | None:
    """Return the reading of a MeCab word, without the colloquial form of some adjectives (丸い: マリイ -> マルイ)."""
    kana, plain = _field(word, "kana"), _field(word, "kanaBase")
    if kana and plain and _field(word, "pos1") == "形容詞" and word.surface == _field(word, "orthBase"):
        # A voiced start is right inside a compound (興味深い, ぶかい).
        return plain if plain[0] == kana[0] else kana
    return kana


class ReadingAnalyzer:
    """Splits text into words with MeCab and gives readings to the kanji."""

    def __init__(
        self,
        model_provider: model.ReadingModelProvider | None = None,
        tagger: Any = None,
    ) -> None:
        self._model_provider = model_provider or model._default_provider
        self._tagger = tagger
        self._tagger_lock = threading.Lock()

    @property
    def model_provider(self) -> model.ReadingModelProvider:
        return self._model_provider

    def _loaded_tagger(self) -> Any:
        """Return the MeCab tagger. The caller holds the lock."""
        if self._tagger is None:
            import fugashi

            self._tagger = fugashi.Tagger()
        return self._tagger

    def tokens(self, text: str) -> list[Token]:
        """Return the MeCab tokens of ``text``. Several threads can call it."""
        with self._tagger_lock:
            words = list(self._loaded_tagger()(text))
        out: list[Token] = []
        pos = 0
        for word in words:
            surface = word.surface
            start = text.find(surface, pos)
            pos = start + len(surface)
            base = _field(word, "orthBase") or (_field(word, "lemma") or surface).split("-")[0]
            out.append(Token(
                start, surface, _kana(word), base, _field(word, "pos1") or "",
                _field(word, "pos2") or "", _field(word, "pos3") or "", _field(word, "pos4") or "",
            ))
        return out

    def _tokenize(self, text: str) -> list[Token]:
        if self is _default_analyzer:
            return tokens(text)
        return self.tokens(text)

    def add_furigana(self, text: str, use_model: bool = True) -> list[Segment]:
        """Return ``text`` as segments, with readings over the kanji."""
        segments = self._analyze(text, 0, len(text), use_model)
        return _join(self._with_joined_words(text, segments) if use_model else segments)

    def _with_joined_words(self, text: str, segments: list[Segment]) -> list[Segment]:
        """Return the segments with one reading over each word that the model joins."""
        reading_model = self._model_provider.get()
        if reading_model is None:
            return segments
        segments = _with_known_words(segments, reading_model.known_words)
        # The model corrects the first pass: MeCab and the counters, without the readings that it chose itself.
        first_pass = _pieces(segments)
        if not any(spans(text, first_pass, reading_model.joiner.words)):
            return segments
        joined = [word for word in reading_model.joiner.join(text, first_pass, self._tokenize(text))
                  if not _after_number(text, word.start)]
        return _replace_words(text, segments, joined)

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
        skip_to = 0
        for index, token in enumerate(tokens_list):
            if index < skip_to:
                continue
            if token.start > pos:
                segments.append(Segment(chunk[pos:token.start]))
                previous_counter = ""
            skip_to, handled = _kanji_counter(tokens_list, index, chunk, segments)
            if skip_to:
                last = tokens_list[skip_to - 1]
                pos = last.start + len(last.text)
            else:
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
                parts = decided = split_okurigana(token.text, reading)
                if use_model and neighbors is not None:
                    decided = self._with_model(token, parts, text, start + token.start, neighbors)
                segments += [Segment(t, r, first) for (t, r), (_, first) in zip(decided, parts, strict=True)]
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

    def dictionary_readings(self, word: str) -> list[str]:
        """Return the MeCab readings of ``word`` as one word. A single kanji has none: its okurigana is missing."""
        if len(_KANJI.findall(word)) < 2:
            return []
        with self._tagger_lock:
            paths = [list(path) for path in self._loaded_tagger().nbestToNodeList(word, DICTIONARY_PATHS)]
            found = [_field(path[0], "kana") or "" for path in paths if len(path) == 1]
        return [reading for reading in map(kata_to_hira, found) if _HIRAGANA.fullmatch(reading)]

    def candidate_readings(self, base: str, current: str = "") -> list[str]:
        """Return the readings to offer for a word: current, known, lexicon and MeCab dictionary."""
        reading_model = self._model_provider.get()
        candidates = [current]
        candidates += ALTERNATIVE_READINGS.get(base, []) + (reading_model.readings(base) if reading_model else [])
        candidates += self.dictionary_readings(base)
        seen: set[str] = set()
        out: list[str] = []
        for candidate in candidates:
            if candidate and candidate not in seen:
                seen.add(candidate)
                out.append(candidate)
        return out


_default_analyzer = ReadingAnalyzer(model._default_provider)


def analyzer() -> ReadingAnalyzer:
    """Return the app analyzer, the one that the functions of this module use."""
    return _default_analyzer


def tokens(text: str) -> list[Token]:
    """Return the MeCab tokens of ``text``, from the app analyzer."""
    return _default_analyzer.tokens(text)


def counter_reading(number: str, counter: str, before: str, after: str) -> tuple[str, bool]:
    """Return ``(reading of the counter, whether it covers the number too)`` after a number in digits."""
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


def number_reading(value: int, counter: str, fraction: bool = False) -> str:
    """Return the reading of a number before ``counter``, from 1 to 9999: 三百 before 回 -> さんびゃっ.

    In a fraction (十分の一), the last figure keeps its normal reading."""
    thousands, rest = divmod(value, 1000)
    hundreds, rest = divmod(rest, 100)
    tens, units = divmod(rest, 10)
    reading = THOUSANDS.get(thousands, "") + HUNDREDS.get(hundreds, "")
    if tens:
        reading += ("" if tens == 1 else _UNITS[tens]) + "じゅう"
    if units:
        reading += UNIT_BEFORE_COUNTER.get(units, {}).get(counter, _UNITS[units])
    if not fraction and model.to_kanji(value)[-1] in GEMINATION.get(counter, ()):
        # いち, ろく, はち, じゅう and ひゃく/びゃく/ぴゃく lose their last kana.
        reading = reading[:-1] + "っ"
    return reading


def add_furigana(text: str, use_model: bool = True) -> list[Segment]:
    """Return ``text`` as segments with readings over the kanji, from the app analyzer."""
    return _default_analyzer.add_furigana(text, use_model=use_model)


def _neighbors(tokens_list: list[Token], start: int) -> Neighbors:
    """Return the tokens with positions in the full text, their starts and their ends, for the model."""
    positioned = tokens_list if start == 0 else [replace(token, start=token.start + start) for token in tokens_list]
    return positioned, [token.start for token in positioned], [token.start + len(token.text) for token in positioned]


def _pieces(segments: list[Segment]) -> list[Piece]:
    """Return the kanji segments of the first pass and their places. The reading is empty when MeCab has none."""
    out, pos = [], 0
    for segment in segments:
        end = pos + len(segment.text)
        if segment.ruby or has_kanji(segment.text):
            out.append(Piece(pos, end, segment.first or segment.ruby or ""))
        pos = end
    return out


def _with_known_words(segments: list[Segment], words: Mapping[str, str]) -> list[Segment]:
    """Return the segments with the reading of the whole words that MeCab cannot read (妊活) or reads wrong (鶏肉)."""
    return [Segment(segment.text, words[segment.text]) if segment.text in words else segment for segment in segments]


def _after_number(text: str, start: int) -> bool:
    """Return whether a counter is at ``start``: a number goes before it."""
    return text[start - 1:start] in _NUMBER_CHARS and text[start:start + 1] in COUNTERS


def _replace_words(text: str, segments: list[Segment], words: list[Piece]) -> list[Segment]:
    """Return the segments with each word in the place of the ones that it covers."""
    out, pos, pending = [], 0, list(words)
    for segment in segments:
        end = pos + len(segment.text)
        while pending and pending[0].end <= pos:
            pending.pop(0)
        if not pending or end <= pending[0].start:
            out.append(segment)
        elif pos == pending[0].start:
            out.append(Segment(text[pos:pending[0].end], pending[0].reading))
        pos = end
    return out


def _is_suffix(text: str, counter: str) -> bool:
    """Return whether ``text`` is a counter suffix that may follow ``counter`` (中 only after 日 and 年)."""
    return text in COUNTER_SUFFIXES and counter in SUFFIX_ONLY_AFTER.get(text, (counter,))


def _counter(token: Token, chunk: str, segments: list[Segment]) -> str:
    """Append the segments of ``token`` if it is a counter after digits.

    Return the counter, "reanalyze" after a suffix, or empty when it is not a counter."""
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
    if over_number:
        trimmed = _without_tail(segments, previous_digits)
        if trimmed is not None:
            segments[:] = [*trimmed, Segment(previous_digits + digits_in_token + counter, reading)]
            return _with_suffix(segments, counter, suffix)
        reading = COUNTERS[counter]
    if digits_in_token:
        segments.append(Segment(digits_in_token))
    segments.append(Segment(counter, reading))
    return _with_suffix(segments, counter, suffix)


def _with_suffix(segments: list[Segment], counter: str, suffix: str) -> str:
    """Append the suffix that shares the token with the counter. Return the counter, or "reanalyze" after a suffix."""
    if not suffix:
        return counter
    segments.append(Segment(suffix, COUNTER_SUFFIXES[suffix]))
    return "reanalyze"


def _kanji_counter(tokens_list: list[Token], index: int, chunk: str, segments: list[Segment]) -> tuple[int, str]:
    """Append the segments of a kanji number at ``index`` and its counter. After 第, the number has no special reading.

    Return the index after the counter and the result of ``_with_suffix``, or ``(0, "")`` without a counter."""
    first = tokens_list[index]
    if first.pos2 != "数詞" or chunk[first.start - 1:first.start] in _NUMBER_CHARS:
        return 0, ""
    end, following = first.start, index
    while (following < len(tokens_list) and tokens_list[following].pos2 == "数詞"
           and tokens_list[following].start == end and set(tokens_list[following].text) <= _KANJI_NUMERALS):
        end += len(tokens_list[following].text)
        following += 1
    value = KANJI_NUMBERS.get(chunk[first.start:end])
    if value is None or following == len(tokens_list) or tokens_list[following].start != end:
        return 0, ""
    token = tokens_list[following]
    match = _WITH_COUNTER.fullmatch(token.text)
    if not match or match.group(1):
        return 0, ""
    counter, suffix = match.group(2), match.group(3) or ""
    if suffix and not _is_suffix(suffix, counter):
        return 0, ""
    number = chunk[first.start:end]
    after = suffix + chunk[token.start + len(token.text):]
    before = chunk[:first.start]
    reading, over_number = counter_reading(str(value), counter, before, after)
    if over_number and before.endswith("第"):
        reading, over_number = COUNTERS[counter], False
    if over_number:
        segments.append(Segment(number + counter, reading))
    else:
        segments += [Segment(number, number_reading(value, counter, reading == "ぶん")), Segment(counter, reading)]
    return following + 1, _with_suffix(segments, counter, suffix)


def _without_tail(segments: list[Segment], text: str) -> list[Segment] | None:
    """Return the segments without ``text`` at the end, or None if they do not end with it."""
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
    """Return the readings to offer for a word, from the app analyzer."""
    return _default_analyzer.candidate_readings(base, current)


def _join(segments: list[Segment]) -> list[Segment]:
    """Return the segments with neighbors without furigana joined, for cleaner HTML."""
    out: list[Segment] = []
    for segment in segments:
        if out and segment.ruby is None and out[-1].ruby is None:
            out[-1] = Segment(out[-1].text + segment.text)
        else:
            out.append(segment)
    return out
