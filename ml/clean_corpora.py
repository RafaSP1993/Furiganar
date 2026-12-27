"""Readers of the openly licensed corpora. Every reader yields the same ``Sentence``."""

import bz2
import html
import io
import re
import xml.etree.ElementTree as ET
import zipfile
from collections import Counter
from collections.abc import Iterable, Iterator
from pathlib import Path
from typing import NamedTuple

from ml import candidates as cand

DATA = cand.DATA
TATOEBA = DATA / "tatoeba" / "jpn_transcriptions.tsv.bz2"
TANAKA_PD = DATA / "tanaka_pd" / "examples_pd.gz"
ITA = (DATA / "ita" / "emotion_transcript_ruby_utf8.txt", DATA / "ita" / "recitation_transcript_ruby_utf8.txt")
ROHAN = (DATA / "rohan" / "Rohan4600_transcript_utf8.txt",)
NDL = DATA / "ndl_shosi" / "shosi_dataset.zip"
WIKINEWS = DATA / "wikinews" / "jawikinews-latest-pages-articles.xml.bz2"
NDL_ERRATA = DATA / "ndl_shosi" / "2026_shosi_dataset_errata.txt"

_MARK = re.compile(r"\[([^\[\]|]+)((?:\|[^\[\]|]*)+)\]")
_RUBY = re.compile(rf"([{cand._KANJI}]+)\(([^()]*)\)")
_ERRATUM = re.compile(r"ファイル名: (\S+)\s+行番号: (\d+)")

_LAST_SECTION = re.compile(r"^=+\s*(情報源|出典|関連|外部リンク|脚注|参考|ソース).*$", re.MULTILINE)
_BLOCKS = re.compile(r"<!--.*?-->|<(ref|gallery|table|math|timeline)\b[^>]*?(?:/>|>.*?</\1>)", re.DOTALL | re.IGNORECASE)
_TEMPLATE = re.compile(r"\{\{[^{}]*\}\}")
_TABLE = re.compile(r"\{\|.*?\|\}", re.DOTALL)
_FILE = re.compile(r"\[\[(?:ファイル|画像|File|Image|Category|カテゴリ)\s*:(?:[^\[\]]|\[\[[^\[\]]*\]\])*\]\]", re.IGNORECASE)
_LINK = re.compile(r"\[\[(?:[^\[\]|]*\|)?([^\[\]|]*)\]\]")
_WEB_LINK = re.compile(r"\[https?://\S+\s*([^\]]*)\]")
_TAG = re.compile(r"</?[a-zA-Z][^>]*>")
_DATELINE = re.compile("^【[^】]*】")
_MARKUP = re.compile(r"[\[\]{}|<>=*#_~^\\\ue000]|、[、。）]|（[、。）]|^[、。）]|《|https?:|[※→●■◆○△▲▼【】]")
# Marks where a template was. It can hide words, so a sentence with a gap is not used.
_GAP = "\ue000"
SHORTEST = 10


class Sentence(NamedTuple):
    """A sentence and its ``(start, end, reading)`` spans, as the corpus gives them."""

    corpus: str
    unit: str
    text: str
    spans: list[tuple[int, int, str]]


def read_tanaka(path: Path = cand.TANAKA, corpus: str = "tanaka", encoding: str = "utf-8") -> Iterator[Sentence]:
    """Yield Tanaka sentences without the readings that its dictionary form gets wrong (来)."""
    for unit, text, chunks in cand.read_tanaka(path, encoding=encoding):
        spans = [(start, end, reading) for start, end, chunk, reading, _ in chunks
                 if not cand.false_label("tanaka", chunk, text, end)]
        yield Sentence(corpus, unit.replace("tanaka", corpus, 1), text, spans)


def read_public_domain_tanaka(path: Path = TANAKA_PD) -> Iterator[Sentence]:
    yield from read_tanaka(path, "tanaka_pd", "euc_jis_2004")


def tatoeba_sentence(unit: str, transcription: str) -> Sentence | None:
    """Read a transcription with ``[漢字|か|ん|じ]`` or ``[漢字|かんじ]`` marks; None if a mark is not well formed."""
    text, spans, position = "", [], 0
    for mark in _MARK.finditer(transcription):
        text += transcription[position:mark.start()]
        position = mark.end()
        word, readings = mark[1], mark[2][1:].split("|")
        offset = len(text)
        text += word
        if not cand.ES_KANJI.search(word):
            continue
        if len(readings) == len(word):
            spans += [(offset + chunk.start(), offset + chunk.end(), "".join(readings[chunk.start():chunk.end()]))
                      for chunk in cand.KANJI_SPAN.finditer(word)]
        elif len(readings) == 1:
            aligned = cand.tanaka_chunks(word, readings[0], word, 0, len(word))
            # A mark over digits and kanji (2月|にがつ) has one reading for both: it is left without a label.
            spans += [(offset + start, offset + end, reading) for start, end, _, reading in aligned or []]
        else:
            return None
    text += transcription[position:]
    return None if "[" in text or "]" in text else Sentence("tatoeba", unit, text, spans)


def read_tatoeba(path: Path = TATOEBA, discards: Counter[str] | None = None) -> Iterator[Sentence]:
    """Yield the transcriptions reviewed by a person."""
    discards = discards if discards is not None else Counter()
    with bz2.open(path, "rt", encoding="utf-8") as file:
        for line in file:
            fields = line.rstrip("\n").split("\t")
            if len(fields) != 5 or not fields[3]:
                discards["tatoeba: sin revisar por una persona"] += 1
                continue
            sentence = tatoeba_sentence(f"tatoeba:{fields[0]}", fields[4])
            if sentence is None:
                discards["tatoeba: marcas mal repartidas"] += 1
            else:
                yield sentence


def read_ruby_list(corpus: str, paths: Iterable[Path]) -> Iterator[Sentence]:
    """Yield the sentences of ITA and ROHAN: ``ID:漢字(かんじ)…,KATAKANA``."""
    for path in paths:
        for line in Path(path).read_text(encoding="utf-8-sig").splitlines():
            unit, separator, rest = line.partition(":")
            if not separator:
                continue
            marked = rest.rsplit(",", 1)[0]
            text, spans, position = "", [], 0
            for ruby in _RUBY.finditer(marked):
                text += marked[position:ruby.start()]
                position = ruby.end()
                spans.append((len(text), len(text) + len(ruby[1]), ruby[2]))
                text += ruby[1]
            text += marked[position:]
            if "(" not in text:
                yield Sentence(corpus, f"{corpus}:{unit}", text, spans)


def read_errata(path: Path = NDL_ERRATA) -> set[tuple[str, int]]:
    """Return the ``(file, line number)`` of the titles that the NDL marks as wrong."""
    with open(path, encoding="utf-8-sig") as file:
        return {(match[1], int(match[2])) for match in map(_ERRATUM.match, file) if match}


def read_ndl(path: Path = NDL, errata: set[tuple[str, int]] | None = None, discards: Counter[str] | None = None
             ) -> Iterator[Sentence]:
    """Yield the titles of the NDL corpus, read from the zip, without those in the errata."""
    discards = discards if discards is not None else Counter()
    errata = errata if errata is not None else read_errata()
    with zipfile.ZipFile(path) as archive:
        for name in sorted(archive.namelist()):
            if not name.endswith(".txt"):
                continue
            filename = name.replace("\\", "/").rsplit("/", 1)[-1]
            with io.TextIOWrapper(archive.open(name), encoding="utf-8-sig") as file:
                for number, title, chunks in cand.read_blocks(file, discards, "ndl"):
                    if (filename, number) in errata:
                        discards["ndl: en la fe de erratas"] += 1
                    else:
                        yield Sentence("ndl", f"{filename}:{number}", title,
                                       [(start, end, reading) for start, end, _, reading, _ in chunks])


def read_aozora(path: Path = cand.AOZORA, discards: Counter[str] | None = None) -> Iterator[Sentence]:
    for unit, text, chunks in cand.read_aozora(path, discards):
        yield Sentence("aozora", unit, text, [(start, end, reading) for start, end, _, reading, _ in chunks])


def plain_paragraphs(wikitext: str) -> list[str]:
    """Return the prose paragraphs of an article, without markup, lists or sources."""
    text = _BLOCKS.sub("", html.unescape(wikitext))
    last = _LAST_SECTION.search(text)
    text = text[:last.start()] if last else text
    previous = ""
    while previous != text:
        previous, text = text, _TEMPLATE.sub(_GAP, text)
    text = _LINK.sub(r"\1", _FILE.sub("", _TABLE.sub("", text)))
    text = _TAG.sub("", _WEB_LINK.sub(r"\1", text)).replace("'''", "").replace("''", "")
    lines = (line.strip(f" \t\u3000{_GAP}") for line in text.splitlines())
    return [_DATELINE.sub("", line).strip() for line in lines if line and line[0] not in "=*#:;|!{}"]


def read_wikinews(path: Path = WIKINEWS) -> Iterator[Sentence]:
    """Yield the whole sentences of the articles, without readings: the corpus has none."""
    with bz2.open(path) as stream:
        for _, page in ET.iterparse(stream):
            if not page.tag.endswith("}page"):
                continue
            found = {element.tag.rpartition("}")[2]: element for element in reversed(list(page.iter()))}
            if found["ns"].text == "0" and "redirect" not in found:
                unit = f"wikinews:{found['id'].text}"
                for paragraph in plain_paragraphs(found["text"].text or ""):
                    for text in re.findall("[^。]+。", paragraph):
                        if len(text) >= SHORTEST and not _MARKUP.search(text) and cand.ES_KANJI.search(text):
                            yield Sentence("wikinews", unit, text.strip(), [])
            page.clear()
