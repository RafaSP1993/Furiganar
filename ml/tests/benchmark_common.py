"""Shared helpers for the benchmark and control-set tests."""
import re
from dataclasses import dataclass
from html import escape, unescape
from pathlib import Path

DATA = Path(__file__).parent / "datos"
DEFECTOS = DATA / "textos_control_defectos.tsv"
PRENSA = DATA / "textos_control_prensa.md"
TEXTS_PRENSA = {"shuri", "itami", "kataller", "imizu", "takamachi"}
EXTERNO = DATA / "banco" / "externo.tsv"

KANJI = "㐀-䶿一-鿿々〆ヶ"
ANOTECION = re.compile(rf"｜([^｜《》]+)《([^《》]*)》|([{KANJI}]+)《([^《》]*)》")
ES_KANJI = re.compile(rf"[{KANJI}]")
READING = re.compile(r"[ぁ-ゖー]+")
SEGMENTO = re.compile(r"<ruby>(.*?)<rt>(.*?)</rt></ruby>|<[^>]*>|[^<]+", re.S)
COLUMNAS = ("id", "palabra", "inicio", "fin", "lecturas", "frase", "registro", "dificil", "confianza", "nota")


@dataclass
class Word:
    start: int
    end: int
    readings: list[str]


@dataclass
class Paragraph:
    text: str
    words: list[Word]


def read_paragraph(line: str) -> Paragraph:
    """Split the text from its annotations."""
    text, words, pos = "", [], 0
    for m in ANOTECION.finditer(line):
        base, reading = (m.group(1), m.group(2)) if m.group(1) else (m.group(3), m.group(4))
        text += line[pos:m.start()]
        readings = [] if reading == "?" else reading.split("|")
        words.append(Word(len(text), len(text) + len(base), readings))
        text += base
        pos = m.end()
    return Paragraph(text + line[pos:], words)


def texts() -> dict[str, list[Paragraph]]:
    """Return all control texts as ``{key: paragraphs}``."""
    out: dict[str, list[Paragraph]] = {}
    for path in sorted(DATA.glob("textos_control_*.md")):
        key = None
        for line in path.read_text(encoding="utf-8").splitlines():
            if line.startswith("## "):
                key = line[3:].split(" · ")[0].strip()
                assert key not in out, f"clave repetida: {key}"
                out[key] = []
            elif key and line.strip():
                out[key].append(read_paragraph(line))
    return out


def defects() -> dict[tuple[str, str, int], str]:
    """Return known failures as ``{(text, word, occurrence): note}``."""
    out = {}
    if DEFECTOS.exists():
        for line in DEFECTOS.read_text(encoding="utf-8").splitlines():
            if line.strip() and not line.startswith("#") and not line.startswith("texto\t"):
                text, word, occurrence, *note = line.split("\t")
                out[(text, word, int(occurrence))] = note[0] if note else ""
    return out


def html_segments(html: str):
    """Return the ``(text, reading)`` segments of the HTML produced by ``furiganize_html``."""
    from furiganar.readings import Segment

    out = []
    for m in SEGMENTO.finditer(html):
        if m.group(1) is not None:
            out.append(Segment(unescape(m.group(1)), unescape(m.group(2))))
        elif not m.group(0).startswith("<"):
            out.append(Segment(unescape(m.group(0))))
    return out


def app_segments(text: str, use_model: bool = True):
    """Return the segments of a paragraph through the "Add furigana" path (as a document ``<div>``)."""
    from furiganar.readings import add_furigana
    from furiganar.render import furiganize_html

    analyze = add_furigana if use_model else (lambda t: add_furigana(t, use_model=False))
    segs = html_segments(furiganize_html(f"<div>{escape(text, quote=False)}</div>", analyze))
    assert "".join(s.text for s in segs) == text, "Añadir furigana ha cambiado el texto"
    return segs


def reading_at(sentence: str, start: int, end: int, analyze) -> str:
    """Return the reading the analyzer (text -> segments) gives for ``sentence[start:end]``."""
    from furiganar.readings import kata_to_hira

    pos, parts = 0, []
    for seg in analyze(sentence):
        a, b = pos, pos + len(seg.text)
        pos = b
        if b <= start or a >= end:
            continue
        if a < start or b > end:
            if seg.ruby is None:
                parts.append(kata_to_hira(seg.text[max(start, a) - a: min(end, b) - a]))
                continue
            return "?(" + seg.text + "=" + seg.ruby + ")"
        parts.append(seg.ruby if seg.ruby else kata_to_hira(seg.text))
    return "".join(parts)


def compare(text, words, segs):
    """Return ``[(start, end, expected, obtained)]`` per word."""
    out, k = [], 0
    while k < len(words):
        j = k
        while j + 1 < len(words) and words[j + 1].start == words[j].end:
            j += 1
        group = words[k:j + 1]
        loose = [(w, reading_at(text, w.start, w.end, lambda _: segs)) for w in group]
        if any(o.startswith("?") for _, o in loose) and all(w.readings for w in group):
            expected = [""]
            for w in group:
                expected = [a + b for a in expected for b in w.readings]
            start, end = group[0].start, group[-1].end
            out.append((start, end, expected, reading_at(text, start, end, lambda _: segs)))
        else:
            out += [(w.start, w.end, w.readings, o) for w, o in loose if w.readings and not o.startswith("?")]
        k = j + 1
    return out


def furigana_around(segs, start, end, margin=6):
    """Return the app's furigana around a word, e.g. ``日本(にほん) 人(にん)``."""
    out, pos = [], 0
    for s in segs:
        a, b = pos, pos + len(s.text)
        pos = b
        if b > start - margin and a < end + margin:
            out.append(f"{s.text}({s.ruby})" if s.ruby else s.text)
    return " ".join(out)


def read_external(path: Path = EXTERNO) -> tuple[list[dict], list[str]]:
    """Return ``(rows, read errors)`` for the given file."""
    lines = Path(path).read_text(encoding="utf-8").splitlines()
    errors = []
    if not lines or tuple(lines[0].split("\t")) != COLUMNAS:
        return [], [f"cabecera distinta de {COLUMNAS}"]
    rows = []
    for n, line in enumerate(lines[1:], 2):
        if not line.strip():
            continue
        parts = line.split("\t")
        if len(parts) != len(COLUMNAS):
            errors.append(f"línea {n}: {len(parts)} columnas en vez de {len(COLUMNAS)}")
            continue
        row = dict(zip(COLUMNAS, parts))
        try:
            row["inicio"], row["fin"] = int(row["inicio"]), int(row["fin"])
        except ValueError:
            errors.append(f"línea {n} ({row['id']}): inicio o fin no son números")
            continue
        rows.append(row)
    return rows, errors
