"""The cleaning that every corpus goes through before training."""

import re
import unicodedata
from collections import Counter, defaultdict
from collections.abc import Iterable, Mapping
from typing import NamedTuple

from ml import candidates as cand
from ml.clean_corpora import Sentence
from ml.decisions import DecisionRecorder, Point

SPELLING_MINIMUM = 5
RARE = 0.005
LONGEST = 5
# Tanaka only gives the reading of some words, so a kanji without reading is normal there.
PARTIAL = {"tanaka", "tanaka_pd"}
# KWDLC and Wikipedia leave the numbers without reading.
MEASURED = {"kwdlc", "wikipedia"}
_OLD_KANA = re.compile("[ゐゑヰヱゝゞヽヾ]")
_MODERN = str.maketrans("ぢづ", "じず")
_NUMBER = "num=1"

Counts = dict[str, Counter[str]]


class Example(NamedTuple):
    """A labelled point of the app: the model learns ``reading`` from ``mecab`` and ``context``."""

    corpus: str
    unit: str
    sentence: str
    start: int
    end: int
    chunk: str
    reading: str
    mecab: str
    context: tuple[str, ...]


def without_voicing(reading: str) -> str:
    """Return the reading without dakuten and handakuten."""
    return "".join(char for char in unicodedata.normalize("NFD", reading) if char not in "\u3099\u309a")


class Spelling:
    """The usual ぢ/じ and づ/ず of each word, taken from Tanaka and Tatoeba."""

    def __init__(self, counts: Mapping[str, Mapping[str, int]]) -> None:
        self._usual: dict[tuple[str, str], str] = {}
        self._voicing: dict[str, dict[str, set[str]]] = {}
        for chunk, readings in counts.items():
            families: defaultdict[str, list[tuple[int, str]]] = defaultdict(list)
            voicing: defaultdict[str, set[str]] = defaultdict(set)
            for reading, number in readings.items():
                families[reading.translate(_MODERN)].append((number, reading))
                voicing[without_voicing(reading)].add(reading)
            for family, forms in families.items():
                number, usual = max(forms)
                if number >= SPELLING_MINIMUM:
                    self._usual[(chunk, family)] = usual
            self._voicing[chunk] = dict(voicing)

    def usual(self, chunk: str, reading: str, mecab: str) -> str:
        """Return the reading with its usual spelling; MeCab's when the corpora have few examples."""
        family = reading.translate(_MODERN)
        usual = self._usual.get((chunk, family))
        if usual:
            return usual
        return mecab if mecab.translate(_MODERN) == family else reading

    def only_voicing_differs(self, chunk: str, reading: str) -> bool:
        """Return whether the corpora know this reading only with another voicing (かわ, not がわ)."""
        known = self._voicing.get(chunk, {}).get(without_voicing(reading))
        return bool(known) and reading not in known  # type: ignore[operator]


def cut(start: int, end: int, reading: str, spans: Mapping[tuple[int, int], str]) -> list[tuple[int, int, str]] | None:
    """Split a corpus span like the app does; None if the readings do not fit."""
    if (start, end) in spans:
        return [(start, end, reading)]
    pieces, position = [], start
    ends = {piece_start: piece_end for piece_start, piece_end in spans}
    while position < end:
        piece_end = ends.get(position)
        if piece_end is None or piece_end > end:
            return None
        pieces.append((position, piece_end, spans[(position, piece_end)]))
        position = piece_end
    if "".join(piece[2] for piece in pieces) == reading:
        return pieces
    fits = []
    for index, (piece_start, piece_end, _) in enumerate(pieces):
        before = "".join(piece[2] for piece in pieces[:index])
        after = "".join(piece[2] for piece in pieces[index + 1:])
        rest = reading[len(before):len(reading) - len(after)]
        if rest and reading == before + rest + after and len(rest) <= LONGEST * (piece_end - piece_start):
            fits.append([*pieces[:index], (piece_start, piece_end, rest), *pieces[index + 1:]])
    return fits[0] if len(fits) == 1 else None


class Cleaner:
    """Turn the sentences of any corpus into examples, with the same rules for all."""

    def __init__(self, spelling: Spelling, discards: Counter[str] | None = None) -> None:
        self._spelling = spelling
        self._recorder = DecisionRecorder()
        self.discards: Counter[str] = discards if discards is not None else Counter()

    def _discard(self, corpus: str, reason: str) -> None:
        self.discards[f"{corpus}: {reason}"] += 1

    def clean(self, sentence: Sentence) -> list[Example]:
        """Return the examples of a sentence."""
        corpus, unit, text, spans = sentence
        composed = unicodedata.normalize("NFC", text)
        if len(composed) != len(text) or "\n" in text or "\t" in text:
            self._discard(corpus, "frase con caracteres que cambian de sitio")
            return []
        if _OLD_KANA.search(text) or any(_OLD_KANA.search(reading) for _, _, reading in spans):
            self._discard(corpus, "frase en japonés antiguo")
            return []
        if corpus not in PARTIAL | MEASURED:
            read = {index for start, end, _ in spans for index in range(start, end)}
            if any(cand.ES_KANJI.match(char) and index not in read for index, char in enumerate(text)):
                self._discard(corpus, "frase con kanji sin lectura")
                return []
        if not spans:
            return []
        points, mecab_spans = self._recorder.analyze(composed)
        by_place = {(point.start, point.end): point for point in points}
        out = []
        for start, end, raw in spans:
            reading = cand.normalize(raw)
            if reading is None:
                self._discard(corpus, "lectura que no es hiragana")
                continue
            if len(reading) > LONGEST * (end - start):
                self._discard(corpus, "lectura demasiado larga")
                continue
            pieces = cut(start, end, reading, mecab_spans)
            if pieces is None:
                self._discard(corpus, "corte distinto al de la app")
                continue
            for piece_start, piece_end, piece_reading in pieces:
                point = by_place.get((piece_start, piece_end))
                if point is None:
                    continue
                example = self._example(sentence._replace(text=composed), point, piece_reading)
                if example:
                    out.append(example)
        return out

    def _example(self, sentence: Sentence, point: Point, reading: str) -> Example | None:
        if sentence.corpus in PARTIAL and _NUMBER in point.context:
            self._discard(sentence.corpus, "contador detrás de un número")
            return None
        reading = self._spelling.usual(point.chunk, reading, point.mecab)
        if sentence.corpus == "ndl" and reading != point.mecab and self._spelling.only_voicing_differs(
                point.chunk, reading):
            self._discard(sentence.corpus, "solo difiere en sonoras")
            return None
        return Example(sentence.corpus, sentence.unit, sentence.text, point.start, point.end, point.chunk, reading,
                       point.mecab, point.context)


def raw_counts(sentences: Iterable[Sentence]) -> Counts:
    """Count the readings of each chunk as the corpus gives them, to learn the usual spelling."""
    out: defaultdict[str, Counter[str]] = defaultdict(Counter)
    for sentence in sentences:
        for start, end, raw in sentence.spans:
            reading = cand.normalize(raw)
            if reading:
                out[cand.canonico(sentence.text[start:end])][reading] += 1
    return dict(out)


def rare_readings(counts: Mapping[str, Counts]) -> set[tuple[str, str, str]]:
    """Return the ``(corpus, chunk, reading)`` with under 0.5% of the chunk's examples and in no other corpus."""
    corpora: defaultdict[tuple[str, str], set[str]] = defaultdict(set)
    for corpus, chunks in counts.items():
        for chunk, readings in chunks.items():
            for reading in readings:
                corpora[(chunk, reading)].add(corpus)
    return {(corpus, chunk, reading)
            for corpus, chunks in counts.items() for chunk, readings in chunks.items()
            for reading, number in readings.items()
            if number < RARE * sum(readings.values()) and corpora[(chunk, reading)] == {corpus}}
