"""Reader for KWDLC's KNP format and the annotated Wikipedia corpus."""

import zipfile
from collections.abc import Iterator
from pathlib import Path
from typing import TypeAlias

from ml.candidates import ES_KANJI, Chunk, Span, canonico, tanaka_chunks, to_hiragana

ML = Path(__file__).resolve().parent

DATA = ML / "datos"
ZIPS = {"kwdlc": DATA / "kwdlc.zip", "wikipedia": DATA / "wikipedia.zip"}
SPLITS = {
    "kwdlc": {"train": "id/split_for_pas/train.id", "dev": "id/split_for_pas/dev.id", "test": "id/test.id"},
    "wikipedia": {"train": "id/train.id", "dev": "id/dev.id", "test": "id/test.id"},
}
_NUMERIC = set("0123456789０１２３４５６７８９〇一二三四五六七八九十百千万億兆.．,，")
Morpheme: TypeAlias = tuple[str, str, str, str]


def morphemes(line: str) -> Morpheme | None:
    """Return ``(form, reading, category, subcategory)`` for a morpheme line, or None if it is not one."""
    if not line or line[0] in "#*+" or line.startswith("EOS"):
        return None
    parts = [part.replace("\0", " ") for part in line.replace("\\ ", "\0").split(" ")]
    if len(parts) < 6:
        return None
    return parts[0], parts[1], parts[3], parts[5]


def sentences(text: str) -> Iterator[tuple[str, list[Morpheme]]]:
    """Yield ``(sid, [morphemes])`` for each sentence of a .knp file."""
    current: list[Morpheme]
    sid, current = None, []
    for line in text.splitlines():
        if line.startswith("# S-ID:"):
            sid, current = line[7:].split(" ")[0], []
        elif line.startswith("EOS"):
            if sid is not None:
                yield sid, current
            sid, current = None, []
        else:
            morpheme = morphemes(line)
            if morpheme:
                current.append(morpheme)


def is_number(form: str, subcategory: str) -> bool:
    """Return whether this is a number (digits or kanji numerals) JUMAN marks as 数詞; 何, 数, 幾 are not."""
    return subcategory == "数詞" and all(char in _NUMERIC for char in form)


def align(form: str, reading: str, sentence: str, start: int, end: int) -> list[Span] | None:
    """Return the kanji chunks of a morpheme with their readings (``tanaka_chunks``); None if unalignable."""
    readings = [to_hiragana(item) for item in reading.split("/") if item]
    aligned = [tanaka_chunks(form, item, sentence, start, end) for item in readings]
    if not aligned or any(item is None for item in aligned):
        return None
    if any([chunk[:3] for chunk in item] != [chunk[:3] for chunk in aligned[0]]  # type: ignore[union-attr]
           for item in aligned):
        return None
    out = []
    for index, (chunk_start, chunk_end, category, _reading) in enumerate(aligned[0]):  # type: ignore[arg-type]
        readings_here = list(dict.fromkeys(item[index][3] for item in aligned))  # type: ignore[index]
        out.append((chunk_start, chunk_end, category, "/".join(readings_here)))
    return out


def chunks(morphemes_: list[Morpheme]) -> tuple[str, list[Chunk], int]:
    """Return ``(sentence, [(start, end, canonical chunk, reading, number)])`` like the candidates readers."""
    sentence = "".join(form for form, _, _, _ in morphemes_)
    out, position, number, unaligned = [], 0, None, 0
    for form, reading, _category, subcategory in morphemes_:
        start, end = position, position + len(form)
        position = end
        if is_number(form, subcategory):
            number = (start, end, form)
            continue
        if ES_KANJI.search(form):
            aligned = align(form, reading, sentence, start, end)
            if aligned is None:
                unaligned += 1
            else:
                for chunk_start, chunk_end, chunk, chunk_reading in aligned:
                    numeric = canonico(number[2]) if number and number[1] == start and chunk_start == start else ""
                    out.append((chunk_start, chunk_end, canonico(chunk), chunk_reading, numeric))
        number = None
    return sentence, out, unaligned


def _name(name: str) -> str:
    return name.replace("\\", "/")


def partition(corpus: str, path: Path | None = None) -> dict[str, str]:
    """Return ``{document: split}`` using the corpus's official partition."""
    path = path or ZIPS[corpus]
    out = {}
    with zipfile.ZipFile(path) as archive:
        names = {_name(name): name for name in archive.namelist()}
        for split, filename in SPLITS[corpus].items():
            for document in archive.read(names[filename]).decode("utf-8").split():
                out[document] = split
    return out


def read(corpus: str, path: Path | None = None, splits: tuple[str, ...] = ("train", "dev", "test")
         ) -> Iterator[tuple[str, str, str, str, list[Chunk], int]]:
    """Yield ``(split, document, sid, sentence, chunks, unaligned morphemes)`` for each corpus sentence."""
    path = path or ZIPS[corpus]
    documents = partition(corpus, path)
    with zipfile.ZipFile(path) as archive:
        for name in sorted(archive.namelist(), key=_name):
            normalized = _name(name)
            if not (normalized.startswith("knp/") and normalized.endswith(".knp")):
                continue
            document = Path(normalized).stem
            split = documents.get(document)
            if split not in splits:
                continue
            for sid, morphemes_ in sentences(archive.read(name).decode("utf-8")):
                sentence, chunk_list, bad = chunks(morphemes_)
                yield split, document, sid, sentence, chunk_list, bad


def read_org(corpus: str, path: Path | None = None) -> Iterator[tuple[str | None, str, str]]:
    """Yield ``(split, document, sentence)`` from the original text (org/: in Wikipedia, including parentheses)."""
    path = path or ZIPS[corpus]
    documents = partition(corpus, path)
    with zipfile.ZipFile(path) as archive:
        for name in sorted(archive.namelist(), key=_name):
            normalized = _name(name)
            if not (normalized.startswith("org/") and normalized.endswith(".org")):
                continue
            document = Path(normalized).stem
            for line in archive.read(name).decode("utf-8").splitlines():
                if line and not line.startswith("#"):
                    yield documents.get(document), document, line
