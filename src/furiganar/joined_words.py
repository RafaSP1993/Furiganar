"""Words that MeCab splits: a linear SVM joins their pieces under one reading. Does not import Qt or scikit-learn."""

from __future__ import annotations

import math
import re
import unicodedata
from bisect import bisect_right
from collections.abc import Iterator, Mapping, Sequence
from typing import TYPE_CHECKING, NamedTuple

if TYPE_CHECKING:
    from .readings import Token

LONGEST = 4
MINIMUM = 3
SHARE = 0.1
_NUMERALS = "0-9０-９〇一二三四五六七八九十百千万億"
NUMBER = re.compile(f"[{_NUMERALS}]")
_AFTER_NUMBER = re.compile(f"[{_NUMERALS}兆数何]")
_KANJI = re.compile("[一-鿿]")
_MODERN = str.maketrans("ぢづ", "じず")

# {word: {reading: examples}}
Vocabulary = Mapping[str, Mapping[str, int]]


class Piece(NamedTuple):
    """A chunk of kanji with the reading of the first pass."""

    start: int
    end: int
    reading: str


class Candidate(NamedTuple):
    """A word of the vocabulary that covers several pieces, with its reading and what the model looks at."""

    start: int
    end: int
    word: str
    reading: str
    features: tuple[str, ...]


def same_sound(reading: str) -> str:
    """Return the reading with ぢ and づ written as じ and ず, to compare."""
    return reading.translate(_MODERN)


def _without_voicing(reading: str) -> str:
    return "".join(char for char in unicodedata.normalize("NFD", reading) if char not in "\u3099\u309a")


def _bucket(number: int) -> int:
    """Return the size of a number of examples, from 0 to 9."""
    return min(9, number.bit_length())


def spans(text: str, pieces: Sequence[Piece], words: Vocabulary) -> Iterator[tuple[int, int]]:
    """Yield the ``(first, last)`` indices of the adjacent pieces that form a word of the vocabulary."""
    for first in range(len(pieces)):
        for last in range(first + 1, min(first + LONGEST, len(pieces))):
            if pieces[last].start != pieces[last - 1].end:
                break
            if text[pieces[first].start:pieces[last].end] in words:
                yield first, last


def _change(text: str, pieces: Sequence[Piece], reading: str) -> str:
    """Return what the reading changes, without the pieces that agree: 世界中 せかいじゅう -> 中:ちゅう>じゅう."""
    left = list(pieces)
    while len(left) > 1 and reading.startswith(left[0].reading):
        reading = reading[len(left.pop(0).reading):]
    while len(left) > 1 and reading.endswith(left[-1].reading) and len(reading) > len(left[-1].reading):
        reading = reading[: -len(left.pop().reading)]
    surface = "+".join(text[piece.start:piece.end] for piece in left)
    return f"{surface}:{''.join(piece.reading for piece in left)}>{reading}"


def _side(char: str) -> str:
    return "kanji" if _KANJI.match(char) else char


def features(
    text: str, pieces: Sequence[Piece], reading: str, readings: Mapping[str, int], tokens: Sequence[Token],
    starts: Sequence[int],
) -> tuple[str, ...]:
    """Return what the model looks at: the corpora, the characters around and the first pass of MeCab."""
    start, end = pieces[0].start, pieces[-1].end
    word, current = text[start:end], "".join(piece.reading for piece in pieces)
    number, total = readings[reading], sum(readings.values())
    k0, k1 = bisect_right(starts, start) - 1, bisect_right(starts, end - 1) - 1
    size, share = f"n={len(pieces)}", round(10 * number / total)
    seen = _bucket(readings.get(current, 0))
    kind = "sonora" if _without_voicing(reading) == _without_voicing(current) else "otra"
    before = text[start - 1:start]
    before = "num" if _AFTER_NUMBER.match(before) else "kanji" if _KANJI.match(before) else ""
    after = _side(text[end:end + 1])
    change = _change(text, pieces, reading)
    previous = tokens[k0 - 1] if k0 > 0 else None
    following = tokens[k1 + 1] if k1 + 1 < len(tokens) else None
    return (
        size,
        f"ej={_bucket(number)}",
        f"parte={share}",
        f"mecab={seen}",
        f"{size}|parte={share}|mecab={seen}",
        f"{size}|{kind}",
        f"{size}|{kind}|ej={_bucket(number)}",
        f"cambio={change}",
        f"cambio={change}|I={before}",
        f"p={word}|{reading}",
        f"p={word}|{reading}|I={before}",
        f"p={word}|{reading}|D={after}",
        f"I={before}",
        f"{size}|I={before}",
        f"D={after}",
        "pos=" + "+".join(f"{token.type}|{token.pos2}" for token in tokens[k0:k1 + 1]),
        f"pos3={tokens[k0].pos3}|{tokens[k1].pos3}",
        "ant=" + (f"{previous.type}|{previous.pos2}" if previous else "BOS"),
        "sig=" + (f"{following.type}|{following.pos2}" if following else "EOS"),
        f"corte={int(tokens[k0].start != start)}{int(tokens[k1].start + len(tokens[k1].text) != end)}",
        f"largo={len(word)}",
    )


def candidates(text: str, pieces: Sequence[Piece], tokens: Sequence[Token], words: Vocabulary) -> Iterator[Candidate]:
    """Yield the words of the vocabulary that MeCab splits and reads in another way."""
    starts = [token.start for token in tokens]
    for first, last in spans(text, pieces, words):
        covered = pieces[first:last + 1]
        start, end = covered[0].start, covered[-1].end
        word = text[start:end]
        yield from readings_of(text, covered, words[word], tokens, starts)


def readings_of(
    text: str, pieces: Sequence[Piece], readings: Mapping[str, int], tokens: Sequence[Token], starts: Sequence[int]
) -> Iterator[Candidate]:
    """Yield a candidate for each usual reading of a word that is not the one of its pieces."""
    start, end = pieces[0].start, pieces[-1].end
    current, total = same_sound("".join(piece.reading for piece in pieces)), sum(readings.values())
    for reading, number in readings.items():
        if number >= MINIMUM and number >= SHARE * total and same_sound(reading) != current:
            yield Candidate(start, end, text[start:end], reading,
                            features(text, pieces, reading, readings, tokens, starts))


class WordJoiner:
    """The exported model, in pure Python."""

    def __init__(self, words: Vocabulary, weights: Mapping[str, float], bias: float, threshold: float) -> None:
        self.words = words
        self.weights = weights
        self.bias = bias
        self.threshold = threshold

    def score(self, candidate: Candidate) -> float:
        return self.bias + math.fsum(self.weights.get(feature, 0.0) for feature in candidate.features)

    def join(self, text: str, pieces: Sequence[Piece], tokens: Sequence[Token]) -> list[Piece]:
        """Return the words to join, in order. When two overlap, the most likely one stays."""
        scored = [(self.score(candidate), candidate) for candidate in candidates(text, pieces, tokens, self.words)]
        chosen: list[Piece] = []
        for points, candidate in sorted(scored, key=lambda item: -item[0]):
            if points < self.threshold:
                break
            if all(candidate.end <= piece.start or piece.end <= candidate.start for piece in chosen):
                chosen.append(Piece(candidate.start, candidate.end, candidate.reading))
        return sorted(chosen)
