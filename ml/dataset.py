"""Read the Tanaka corpus: words with readings for each sentence (used by ``ml/candidates.py``)."""

import gzip
import re
from collections.abc import Iterator
from pathlib import Path

KANJI = re.compile(r"[㐀-鿿々]")
ENTRY = re.compile(
    r"^(?P<hw>[^(\[{~]+)(?:\((?P<r>[^)]*)\))?(?:\[(?P<s>[^\]]*)\])?(?:\{(?P<f>[^}]*)\})?(?P<c>~)?$"
)

CORPUS_PATH = Path(__file__).parent / "datos" / "examples.utf.gz"


def examples(path: Path = CORPUS_PATH, encoding: str = "utf-8") -> Iterator[tuple[str, str, str, int, int]]:
    """Yield ``(word, reading, sentence, start, end)`` for each entry with a kana reading."""
    with gzip.open(path, "rt", encoding=encoding) as file:
        sentence = None
        for line in file:
            if line.startswith("A: "):
                sentence = line[3:].split("\t")[0]
            elif line.startswith("B: ") and sentence:
                position = 0
                for entry in line[3:].split():
                    match = ENTRY.match(entry)
                    if not match:
                        continue
                    headword, reading, form = match["hw"], match["r"], match["f"] or match["hw"]
                    start = sentence.find(form, position)
                    if start == -1:
                        continue
                    position = start + len(form)
                    if reading and not reading.startswith("#") and KANJI.search(form):
                        yield headword, reading, sentence, start, start + len(form)
