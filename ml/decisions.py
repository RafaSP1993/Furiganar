"""The points of a text where the app asks the reading model."""

from typing import NamedTuple

from furiganar import model, readings
from furiganar.readings import Neighbors, ReadingAnalyzer, Segment, Token


class Point(NamedTuple):
    """A chunk that the model may decide, with MeCab's reading and the context that the app gives the model."""

    start: int
    end: int
    chunk: str
    mecab: str
    context: tuple[str, ...]


class DecisionRecorder(ReadingAnalyzer):
    """Analyze texts like the app, but record the model's points and keep MeCab's readings."""

    def __init__(self) -> None:
        super().__init__()
        self._points: list[Point] = []

    def analyze(self, text: str) -> tuple[list[Point], dict[tuple[int, int], str]]:
        """Return the points and ``{(start, end): reading}`` for every chunk with furigana."""
        self._points = []
        spans, position = {}, 0
        for segment in self.add_furigana(text):
            end = position + len(segment.text)
            if segment.ruby:
                spans[(position, end)] = segment.ruby
            position = end
        return self._points, spans

    def _with_joined_words(self, text: str, segments: list[Segment]) -> list[Segment]:
        """Keep the cuts of MeCab: the words of the lexicon are its chunks."""
        return segments

    def _with_model(self, token: Token, parts: list[tuple[str, str | None]], text: str, start: int,
                    neighbors: Neighbors) -> list[tuple[str, str | None]]:
        tokens, starts, ends = neighbors
        position = start
        for surface, reading in parts:
            end = position + len(surface)
            if reading and not model.is_blocked(token.type, surface, readings.PREFERRED_READINGS):
                context = model.mecab_context(tokens, text, position, end, starts, ends)
                self._points.append(Point(position, end, model.canonical(surface), reading, context))
            position = end
        return parts
