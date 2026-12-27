"""Offline translation from Japanese to English with a small Opus-MT model. Does not import Qt."""

from __future__ import annotations

import os
import re
import threading
import unicodedata
from collections.abc import Callable
from pathlib import Path
from typing import Any, Protocol

from .log import get_logger
from .readings import tokens
from .translation_rules import Protected, protect, restore, rewrite

logger = get_logger(__name__)

MODEL_PATH = Path(__file__).with_name("translation_models") / "en"
MODEL_FILES = ("config.json", "model.bin", "shared_vocabulary.json", "source.spm", "target.spm")
# Usual number of translated characters for each Japanese one, measured on human translations.
USUAL_LENGTH = 2.19
LONGEST_PER_CHARACTER = 3.0
MAX_SENTENCE = 200
BEAM_SIZE = 4
BATCH_SIZE = 16
MAX_PIECES = 256
# Only for a translation that repeats itself. On every sentence they would also change good translations.
RETRY = {"no_repeat_ngram_size": 3, "repetition_penalty": 1.2}

ENDINGS = "。！？"
OPENING, CLOSING = "「『（", "」』）"

_KANA_OR_KANJI = re.compile(
    "[\u3005\u3007\u3041-\u3096\u309d-\u309f\u30a1-\u30fa\u30fd-\u30ff\u31f0-\u31ff\u3400-\u4dbf\u4e00-\u9fff"
    "\uf900-\ufaff\uff66-\uff6f\uff71-\uff9d\U00020000-\U0003ffff]"
)
_INVISIBLE = re.compile("[\u00ad\u200b-\u200f\u202a-\u202e\u2060-\u2064\ufeff]")
_CONTROL = re.compile("[\x00-\x08\x0e-\x1b\x7f-\x9f]")
# Full-width letters and digits, and half-width katakana. NFKC on the whole text would also change ！？（）.
_WIDTH = re.compile("[\uff10-\uff19\uff21-\uff3a\uff41-\uff5a]+|[\uff61-\uff9f]+")
_JAPANESE = "\u3001-\u303f\u3041-\u30ff\u3400-\u4dbf\u4e00-\u9fff\uf900-\ufaff\uff01-\uff0f\uff1a-\uff1f"
_INNER_SPACE = re.compile(f"(?<=[{_JAPANESE}]) (?=[{_JAPANESE}])")
_MARKS = str.maketrans({"!": "！", "?": "？"})


class MissingModelError(RuntimeError):
    """The translation model is missing or cannot be loaded."""


class Decoder(Protocol):
    """An Opus-MT model: it translates sentences and splits a translation into pieces."""

    def decode(self, sentences: list[str], **options: float) -> list[str]: ...

    def pieces(self, translation: str) -> list[str]: ...


def has_japanese(text: str) -> bool:
    """Return whether the text has any kana or kanji."""
    return _KANA_OR_KANJI.search(text) is not None


def normalize_japanese(text: str) -> str:
    """Return Japanese text with one width for each kind of character. Kanji and kana do not change."""
    text = _INVISIBLE.sub("", unicodedata.normalize("NFC", text))
    text = " ".join(_CONTROL.sub(" ", text).split())
    text = _WIDTH.sub(lambda match: unicodedata.normalize("NFKC", match.group()), text)
    text = _INNER_SPACE.sub("", text.translate(_MARKS))
    return unicodedata.normalize("NFC", text)


def split_sentences(text: str) -> list[str]:
    """Return the sentences of a normalized line. Quotes and brackets stay whole unless they are very long."""
    sentences: list[str] = []
    for sentence in _split(text, inside_quotes=False):
        if len(sentence) <= MAX_SENTENCE:
            sentences.append(sentence)
            continue
        for part in _split(sentence, inside_quotes=True):
            sentences.extend(_cut(part))
    return sentences


def _split(text: str, *, inside_quotes: bool) -> list[str]:
    """Return the text cut after each group of sentence endings."""
    sentences, start, depth = [], 0, 0
    for index, char in enumerate(text):
        if char in OPENING:
            depth += 1
        elif char in CLOSING:
            depth = max(0, depth - 1)
        ends = char in ENDINGS and text[index + 1 : index + 2] not in tuple(ENDINGS)
        if ends and (inside_quotes or depth == 0):
            sentences.append(text[start : index + 1].strip())
            start = index + 1
    sentences.append(text[start:].strip())
    return [sentence for sentence in sentences if sentence]


def _cut(text: str) -> list[str]:
    """Return pieces the model accepts, cut after a comma when there is one. The model fails with longer texts."""
    parts = []
    while len(text) > MAX_SENTENCE:
        end = text.rfind("、", 0, MAX_SENTENCE) + 1 or MAX_SENTENCE
        parts.append(text[:end])
        text = text[end:]
    return [*parts, text]


def loops(pieces: list[str]) -> bool:
    """Return whether one to four pieces repeat four times in a row."""
    for size in range(1, 5):
        for start in range(len(pieces) - 4 * size + 1):
            if pieces[start : start + 3 * size] == pieces[start + size : start + 4 * size]:
                return True
    return False


def too_long(japanese: str, translation: str) -> bool:
    """Return whether a translation is over three times the usual length. Very short sentences do not count."""
    return len(japanese) >= 8 and len(translation) > LONGEST_PER_CHARACTER * USUAL_LENGTH * len(japanese)


class Translator:
    """Translates paragraphs to English."""

    def __init__(self, decoder: Decoder) -> None:
        self._decoder = decoder

    def translate(self, paragraph: str) -> str:
        """Return the paragraph translated sentence by sentence, with its line breaks."""
        if not has_japanese(paragraph):
            return paragraph
        lines = [split_sentences(normalize_japanese(line)) for line in paragraph.split("\n")]
        japanese = [sentence for line in lines for sentence in line if has_japanese(sentence)]
        translations = iter(self._translate(japanese))
        return "\n".join(
            " ".join(next(translations) if has_japanese(sentence) else sentence for sentence in line) for line in lines
        )

    def _translate(self, sentences: list[str]) -> list[str]:
        """Return the translations with the right names.

        A sentence that loses a name is translated again with fewer stand-ins, and then with none.
        """
        tries = []
        for sentence in map(rewrite, sentences):
            words = tokens(sentence)
            options = [protect(sentence, words), protect(sentence, words, only_known=True), Protected(sentence, {})]
            tries.append([option for index, option in enumerate(options) if option not in options[:index]])
        done: dict[int, str] = {}
        while len(done) < len(sentences):
            pending = [index for index in range(len(sentences)) if index not in done]
            current = [tries[index].pop(0) for index in pending]
            texts = self._decode([option.text for option in current])
            for index, option, text in zip(pending, current, texts, strict=True):
                restored = restore(text, option.stand_ins)
                if restored is not None:
                    done[index] = restored
        return [done[index] for index in range(len(sentences))]

    def _decode(self, sentences: list[str]) -> list[str]:
        """Return the model translations. Only the ones that fail are translated again, with other options."""
        translations = self._decoder.decode(sentences)
        failed = [index for index, text in enumerate(translations) if self._fails(sentences[index], text)]
        if failed:
            again = self._decoder.decode([sentences[index] for index in failed], **RETRY)
            for index, text in zip(failed, again, strict=True):
                translations[index] = text
        return translations

    def _fails(self, japanese: str, translation: str) -> bool:
        return (
            loops(translation.split())
            or loops(self._decoder.pieces(translation))
            or too_long(japanese, translation)
        )


class OpusDecoder:
    """An int8 Opus-MT model on the CPU."""

    def __init__(self, folder: Path) -> None:
        """Load the model. The libraries are imported here so that they do not slow down the app start."""
        import ctranslate2
        import sentencepiece

        # As bytes: the path can have any character.
        self._source: Any = sentencepiece.SentencePieceProcessor(model_proto=(folder / "source.spm").read_bytes())
        self._target: Any = sentencepiece.SentencePieceProcessor(model_proto=(folder / "target.spm").read_bytes())
        # Half of the processors, so that the window keeps responding.
        threads = max(1, (os.cpu_count() or 2) // 2)
        self._model: Any = ctranslate2.Translator(
            str(folder), device="cpu", compute_type="int8", intra_threads=threads
        )

    def decode(self, sentences: list[str], **options: float) -> list[str]:
        source = [[*self._source.encode(sentence, out_type=str), "</s>"] for sentence in sentences]
        results = self._model.translate_batch(
            source, beam_size=BEAM_SIZE, max_batch_size=BATCH_SIZE, max_decoding_length=MAX_PIECES, **options
        )
        return [str(self._target.decode(result.hypotheses[0])) for result in results]

    def pieces(self, translation: str) -> list[str]:
        return list(self._target.encode(translation, out_type=str))


class TranslatorProvider:
    """Loads the model with the first translation and keeps it."""

    def __init__(self, folder: Path = MODEL_PATH, load: Callable[[Path], Decoder] = OpusDecoder) -> None:
        self._folder = folder
        self._load = load
        self._translator: Translator | None = None
        self._lock = threading.Lock()

    def translate(self, paragraph: str) -> str:
        """Return the paragraph in English. Raise ``MissingModelError`` without the model."""
        return self._get().translate(paragraph)

    def _get(self) -> Translator:
        with self._lock:
            if self._translator is None:
                self._translator = Translator(self._decoder())
            return self._translator

    def _decoder(self) -> Decoder:
        missing = [name for name in MODEL_FILES if not (self._folder / name).is_file()]
        if missing:
            logger.error("Translation model %s: missing %s", self._folder, ", ".join(missing))
            raise MissingModelError("Model files are missing")
        try:
            return self._load(self._folder)
        except (ImportError, OSError, RuntimeError, ValueError) as err:
            logger.error("Could not load the translation model %s: %s", self._folder, err)
            raise MissingModelError("The model cannot be loaded") from err
