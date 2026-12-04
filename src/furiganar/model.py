"""Reading model: linear SVM over candidates. Does not import Qt or scikit-learn."""

from __future__ import annotations

import math
import re
import threading
from bisect import bisect_right
from collections.abc import Iterable, Sequence
from pathlib import Path
from typing import TYPE_CHECKING, Any

from pydantic import ValidationError

from .log import get_logger
from .schemas import ReadingModelData

if TYPE_CHECKING:
    from .readings import Token

logger = get_logger(__name__)

MODEL_PATH = Path(__file__).with_name("model_readings.json")
_KANA = "ぁ-ゟ゠-ヿー"
_KANA_EDGES = re.compile(rf"^[{_KANA}]*(.*?)[{_KANA}]*$", re.S)
_HIRAGANA = re.compile(r"[ぁ-ゖ]+")
_DIGITS = "0123456789０１２３４５６７８９"
_DIGITS_RE = re.compile(r"[0-9０-９]+")
_KANJI_DIGITS = "一二三四五六七八九"
NO_MODEL_TYPES = ("接尾辞", "接頭辞")


def _to_kanji(number: int) -> str:
    """Return 1..9999 in kanji: 10 -> 十, 21 -> 二十一, 105 -> 百五, 2019 -> 二千十九."""
    out = ""
    for value, sign in ((1000, "千"), (100, "百"), (10, "十")):
        digit, number = divmod(number, value)
        if digit:
            out += ("" if digit == 1 else _KANJI_DIGITS[digit - 1]) + sign
    return out + (_KANJI_DIGITS[number - 1] if number else "")


def canonical(text: str) -> str:
    """Return the text with its numbers in kanji: １日 -> 一日, 10分 -> 十分, 20歳 -> 二十歳."""

    def replace(match: re.Match[str]) -> str:
        digits = match.group().translate(str.maketrans("０１２３４５６７８９", "0123456789"))
        if digits.startswith("0") or int(digits) > 9999:
            return match.group()
        return _to_kanji(int(digits))

    return _DIGITS_RE.sub(replace, text)


def core(text: str, start: int, end: int) -> tuple[int, int]:
    """Return the core positions of ``text[start:end]`` (no leading or trailing kana)."""
    match = _KANA_EDGES.fullmatch(text[start:end])
    if match is None or not match.group(1):
        return start, end
    index = start + match.start(1)
    return index, index + len(match.group(1))


def features(text: str, start: int, end: int, n: int = 3) -> list[str]:
    """Return character-context features around the core of ``text[start:end]``."""
    start, end = core(text, start, end)
    left = text[max(0, start - n):start]
    right = text[end:end + n]
    left = "⟨" * (n - len(left)) + left
    right = right + "⟩" * (n - len(right))
    out = ["forma=" + text[start:end]]
    for k in range(1, n + 1):
        out.append(f"I{k}={left[-k]}")
        out.append(f"D{k}={right[k - 1]}")
    out.append("I12=" + left[-2:])
    out.append("D12=" + right[:2])
    out.append("ID=" + left[-1] + "_" + right[0])
    return out


def context(
    sentence: str,
    i: int,
    j: int,
    pos1: str,
    pos2: str,
    previous1: str,
    previous2: str,
    following1: str,
    following2: str,
    particle: int | str,
    number: int | str,
    suru: int | str,
) -> tuple[str, ...]:
    """Return context features for a chunk: surrounding characters and MeCab neighbours."""
    return (
        *features(sentence, i, j)[1:],
        f"pos={pos1}|{pos2}",
        f"ant={previous1}|{previous2}",
        f"sig={following1}|{following2}",
        f"part={particle}",
        f"num={number}",
        f"suru={suru}",
    )


def _token_at(starts: Sequence[int], ends: Sequence[int], pos: int) -> int | None:
    index = bisect_right(starts, pos) - 1
    return index if index >= 0 and pos < ends[index] else None


def mecab_context(
    tokens: Sequence[Token],
    sentence: str,
    i: int,
    j: int,
    starts: Sequence[int] | None = None,
    ends: Sequence[int] | None = None,
) -> tuple[str, ...]:
    """Return the context of ``sentence[i:j]`` from the sentence's MeCab tokens."""
    if starts is None or ends is None:
        starts = [token.start for token in tokens]
        ends = [token.start + len(token.text) for token in tokens]
    k0, k1 = _token_at(starts, ends, i), _token_at(starts, ends, j - 1)
    word = tokens[k0] if k0 is not None else None
    previous = tokens[k0 - 1] if k0 else None
    following = tokens[k1 + 1] if k1 is not None and k1 + 1 < len(tokens) else None
    kp = _token_at(starts, ends, i - 1) if i > 0 else None
    is_number = i > 0 and (sentence[i - 1] in _DIGITS or (kp is not None and kp != k0 and tokens[kp].pos2 == "数詞"))
    return context(
        sentence,
        i,
        j,
        word.type if word else "",
        word.pos2 if word else "",
        previous.type if previous else "BOS",
        previous.pos2 if previous else "",
        following.type if following else "EOS",
        following.pos2 if following else "",
        int(previous is not None and previous.type == "助詞"),
        int(is_number),
        int(following is not None and following.base in ("する", "為る")),
    )


def is_blocked(word_type: str, part: str, preferred: Iterable[str]) -> bool:
    """Return whether the model must not act."""
    return word_type in NO_MODEL_TYPES or any(item in part for item in preferred)


def candidates_for(lexicon: dict[str, int] | None, mecab: str) -> list[str]:
    """Return candidate readings: lexicon ones plus MeCab's; empty when there is nothing to decide."""
    if not lexicon or not _HIRAGANA.fullmatch(mecab or ""):
        return []
    return list(lexicon) + ([mecab] if mecab not in lexicon else [])


def pair_features(
    chunk: str,
    candidate: str,
    mecab: str,
    lexicon: dict[str, int],
    context_features: tuple[str, ...],
) -> list[str]:
    n, top = lexicon.get(candidate, 0), max(lexicon.values())
    relative = max(-3.0, round(2 * (math.log10(n + 1) - math.log10(top + 1))) / 2)
    out = [f"c={candidate}", f"tc={chunk}|{candidate}", f"rel={relative}"]
    if n == top:
        out.append("top")
    if candidate == mecab:
        out.append("m")
        out += ["m|" + feature for feature in context_features]
    out += [feature + "|" + candidate for feature in context_features]
    return out


def score(
    weights: dict[str, float],
    chunk: str,
    candidates: Sequence[str],
    mecab: str,
    lexicon: dict[str, int],
    context_features: tuple[str, ...],
) -> tuple[str, float]:
    """Return ``(best candidate, its probability among candidates)``."""
    points = [
        sum(
            weights.get(feature, 0.0)
            for feature in set(pair_features(chunk, candidate, mecab, lexicon, context_features))
        )
        for candidate in candidates
    ]
    top = max(points)
    exponentials = [math.exp(point - top) for point in points]
    index = exponentials.index(1.0)
    return candidates[index], 1.0 / sum(exponentials)


class ReadingModel:
    """The exported model (pure Python)."""

    def __init__(self, data: ReadingModelData | dict[str, Any]):
        validated = data if isinstance(data, ReadingModelData) else ReadingModelData.model_validate(data)
        self.lexicon: dict[str, dict[str, int]] = validated.lexico
        self.weights: dict[str, float] = validated.pesos
        self.threshold: float = validated.umbral

    @classmethod
    def load(cls, path: Path = MODEL_PATH) -> ReadingModel:
        validated = ReadingModelData.model_validate_json(Path(path).read_text(encoding="utf-8"))
        return cls(validated)

    def decide(self, chunk: str, mecab: str, context_features: tuple[str, ...]) -> str:
        """Return the chunk's final reading: MeCab's unless the model is confident about another."""
        lexicon = self.lexicon.get(chunk)
        candidates = candidates_for(lexicon, mecab)
        if lexicon is None or len(candidates) < 2:
            return mecab
        best, probability = score(self.weights, chunk, candidates, mecab, lexicon, context_features)
        return best if best != mecab and probability >= self.threshold else mecab

    def readings(self, text: str) -> list[str]:
        """Return lexicon readings for a chunk (開 -> あ, ひら; １日 -> いちにち, ついたち)."""
        return [reading for reading in self.lexicon.get(canonical(text), {}) if _HIRAGANA.fullmatch(reading)]


class ReadingModelProvider:
    """Injectable reading-model provider (lazy load with cache and thread lock)."""

    def __init__(self, path: Path = MODEL_PATH) -> None:
        self.path = path
        self._model: ReadingModel | None = None
        self._loaded = False
        self._lock = threading.Lock()

    def get(self, path: Path | None = None) -> ReadingModel | None:
        """Return the app model, or None when there is no model file (the app works without it)."""
        with self._lock:
            target = path if path is not None else self.path
            if not self._loaded or (path is not None and target != self.path):
                self.path = target
                if target.exists():
                    try:
                        self._model = ReadingModel.load(target)
                    except (OSError, ValidationError, ValueError) as err:
                        logger.warning("Could not load reading model %s: %s", target, err)
                        self._model = None
                else:
                    logger.info("No model file at %s; MeCab alone will be used.", target)
                    self._model = None
                self._loaded = True
            return self._model

    def reset(self, path: Path | None = None) -> None:
        """Invalidate the model cache."""
        with self._lock:
            if path is not None:
                self.path = path
            self._model = None
            self._loaded = False


_default_provider = ReadingModelProvider()


def load(path: Path = MODEL_PATH) -> ReadingModel | None:
    """Return the app's default model (delegated to ``ReadingModelProvider``)."""
    return _default_provider.get(path if path != MODEL_PATH else None)
