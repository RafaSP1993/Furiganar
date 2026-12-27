"""Candidate reading lexicon per kanji chunk."""
import gzip
import importlib.util
import io
import itertools
import json
import random
import re
import zipfile
from collections import Counter, defaultdict
from collections.abc import Iterable, Iterator, Set
from pathlib import Path
from typing import Any, TypeAlias

from furiganar.model import canonical as canonico  # noqa: F401
from ml.dataset import examples as tanaka_examples

ML = Path(__file__).resolve().parent
ROOT = ML.parent

DATA = ML / "datos"
AOZORA = DATA / "aozora_dataset.zip"
TANAKA = DATA / "examples.utf.gz"
LEXICON_PATH = DATA / "candidatas_lexico.json.gz"
EXAMPLES_PATH = DATA / "candidatas_ejemplos.tsv.gz"
REPORT_PATH = DATA / "candidatas_informe.md"
SAMPLE_PATH = DATA / "candidatas_muestra.md"
TEXTS = ML / "tests" / "datos"

CORPUS = ("tanaka", "aozora")
MINIMUMS = (1, 5, 10, 20)
PER_READING = 20
SEED = 0

Span: TypeAlias = tuple[int, int, str, str]
Chunk: TypeAlias = tuple[int, int, str, str, str]
ReadingCount: TypeAlias = tuple[str, str, str]
RawCounts: TypeAlias = dict[str, Counter[ReadingCount]]
ChunkMap: TypeAlias = dict[ReadingCount, tuple[str, str, int] | None]
Lexicon: TypeAlias = dict[str, dict[str, list[int]]]

_KANJI = "㐀-䶿一-鿿々〆ヶ"
ES_KANJI = re.compile(f"[{_KANJI}]")
KANJI_SPAN = re.compile(f"[{_KANJI}]+")
_KANA_INSIDE = re.compile(r"[ぁ-ゖァ-ヴー]+")
_CORE = re.compile(r"[ぁ-ゖァ-ヴー]*(.*?)[ぁ-ゖァ-ヴー]*", re.S)
_HIRAGANAGANA = re.compile(r"[ぁ-ゖ]+")

_ROWS = {
    "a": "あかさたなはまやらわがざだばぱぁゃゎゕ",
    "i": "いきしちにひみりぎじぢびぴぃ",
    "u": "うくすつぬふむゆるぐずづぶぷぅゅゔ",
    "e": "えけせてねへめれげぜでべぺぇゖ",
    "o": "おこそとのほもよろをごぞどぼぽぉょ",
}
_VOWEL = {c: v for v, row in _ROWS.items() for c in row}
_LENGTHEN = {"a": "あ", "i": "い", "u": "う", "e": "いえ", "o": "うお"}


def vowel(c: str) -> str | None:
    """Return the vowel of a kana written in hiragana (None for ん, っ, and non-kana)."""
    return _VOWEL.get(c)


def to_hiragana(s: str) -> str:
    """Convert katakana to hiragana and remove spaces (ー is kept)."""
    s = "".join(chr(ord(c) - 0x60) if "ァ" <= c <= "ヶ" else c for c in s)
    return s.replace(" ", "").replace("　", "")


def variants(reading: str) -> list[str]:
    """Return the possible forms of a reading containing ー (the first is the default); [] if impossible."""
    options, previous = [], None
    for c in reading:
        if c == "ー":
            if previous is None:
                return []
            options.append(_LENGTHEN[previous])
        else:
            previous = vowel(c)
            options.append(c)
    return ["".join(p) for p in itertools.product(*options)]


def normalize(reading: str, attested: Counter[str] | None = None) -> str | None:
    """Return the reading in hiragana without ー; None if it is not a kana reading."""
    reading = to_hiragana(reading)
    if "ー" in reading:
        forms = variants(reading)
        if not forms:
            return None
        seen = [f for f in forms if attested and attested.get(f)]
        reading = max(seen, key=lambda f: attested[f]) if seen else forms[0]  # type: ignore[index]
    return reading if _HIRAGANAGANA.fullmatch(reading) else None


def read_blocks(lines: Iterable[str], discards: Counter[str], corpus: str = "aozora"
                ) -> Iterator[tuple[int, str, list[Chunk]]]:
    """Yield (line number, sentence, chunks) from the furigana format of the NDL: a block for each 行番号."""
    entries: list[list[str]]
    number, sentence, entries = 0, None, []
    for line in itertools.chain(lines, ["行番号: fin"]):
        line = line.rstrip("\r\n")
        if line.startswith("行番号:"):
            if sentence is not None:
                result = _aozora_chunks(sentence, entries, discards, corpus)
                if result is not None:
                    yield number, *result
            digits = line[4:].strip()
            number, sentence, entries = int(digits) if digits.isdecimal() else 0, None, []
            continue
        parts = line.split("\t")
        if len(parts) != 3:
            continue
        if parts[2] == "[入力文]":
            sentence = parts[0]
        elif parts[2] not in ("[入力 読み]", "分かち書き"):
            entries.append(parts)


def read_aozora(path: Path = AOZORA, discards: Counter[str] | None = None) -> Iterator[tuple[str, str, list[Chunk]]]:
    """Yield sentences from the Aozora furigana corpus, read directly from the zip."""
    discards = discards if discards is not None else Counter()
    with zipfile.ZipFile(path) as z:
        for name in z.namelist():
            if not name.endswith(".txt"):
                continue
            source = "/".join(name.split("/")[1:3])
            with io.TextIOWrapper(z.open(name), encoding="utf-8") as f:
                for _, sentence, chunks in read_blocks(f, discards):
                    yield source, sentence, chunks


def _aozora_chunks(sentence: str, entries: list[list[str]], discards: Counter[str], corpus: str = "aozora"
                   ) -> tuple[str, list[Chunk]] | None:
    """Place every chunk in the sentence; None if any is missing (the sentence is discarded)."""
    sentence = sentence.replace("|", "").replace("｜", "").replace("\t", " ")
    chunks: list[Chunk]
    chunks, pos, number = [], 0, None
    for surface, reading, kind in entries:
        if not surface:
            continue
        i = sentence.find(surface, pos)
        if i == -1:
            discards[f"{corpus}: frase con un trozo que no se encuentra"] += 1
            return None
        pos = i + len(surface)
        if kind == "漢字" and ES_KANJI.search(surface):
            num = sentence[number[0]:number[1]] if number and number[1] == i else ""
            chunks.append((i, pos, canonico(surface), to_hiragana(reading), num))
        number = (i, pos) if kind == "漢数字" else None
    return sentence, chunks


def false_label(corpus: str, chunk: str, sentence: str, end: int) -> bool:
    """Tanaka gives every word the reading of its dictionary form. For 来る, the only kanji verb whose stem changes when conjugated (カ変), that reading is wrong outside 来る/来れ: 来た and 来て are き, 来ない is こ."""
    return corpus == "tanaka" and chunk == "来" and sentence[end:end + 1] not in ("る", "れ")


def tanaka_chunks(hw: str, r: str, sentence: str, i: int, end: int) -> list[Span] | None:
    """Return the kanji chunks of a Tanaka entry with their readings; None if they cannot be aligned."""
    m = _CORE.fullmatch(hw)
    if not m.group(1):  # type: ignore[union-attr]
        return None
    a, b = m.span(1)  # type: ignore[union-attr]
    prefix, suffix = to_hiragana(hw[:a]), to_hiragana(hw[b:])
    reading = to_hiragana(r)
    if not (reading.startswith(prefix) and reading.endswith(suffix)) or len(reading) <= len(prefix) + len(suffix):
        return None
    reading = reading[len(prefix):len(reading) - len(suffix)]
    core = hw[a:b]
    k = sentence.find(core, i, end)
    if k == -1:
        return None
    runs, pattern, pos = [], "", 0
    for m in _KANA_INSIDE.finditer(core):
        if m.start() > pos:
            runs.append((pos, m.start()))
            pattern += "(.+?)"
        pattern += re.escape(to_hiragana(m.group()))
        pos = m.end()
    if pos < len(core):
        runs.append((pos, len(core)))
        pattern += "(.+?)"
    m = re.fullmatch(pattern, reading)
    if not m:
        return None
    return [(k + x, k + y, core[x:y], m.group(n + 1))
            for n, (x, y) in enumerate(runs) if ES_KANJI.search(core[x:y])]


def read_tanaka(path: Path = TANAKA, discards: Counter[str] | None = None, encoding: str = "utf-8"
                ) -> Iterator[tuple[str, str, list[Chunk]]]:
    """Yield sentences from the Tanaka corpus with the words that have a reading (ml/dataset.py)."""
    discards = discards if discards is not None else Counter()
    chunks: list[Chunk]
    current, chunks, n = None, [], 0
    for hw, r, sentence, i, j in tanaka_examples(path, encoding):
        if sentence is not current:
            if current is not None and chunks:
                yield f"tanaka:{n}", current, chunks
            current, chunks, n = sentence, [], n + 1
        entry_chunks = tanaka_chunks(hw, r, sentence, i, j)
        if entry_chunks is None:
            entry_chunks = tanaka_chunks(sentence[i:j], r, sentence, i, j)
        if entry_chunks is None:
            discards["tanaka: entrada sin alinear (forma conjugada u otra grafía)"] += 1
        else:
            chunks += [(x, y, canonico(c), reading, "") for x, y, c, reading in entry_chunks]
    if current is not None and chunks:
        yield f"tanaka:{n}", current, chunks


def sources(tanaka: Path = TANAKA, aozora: Path = AOZORA,
            discards: Counter[str] | None = None) -> Iterator[tuple[str, str, str, list[Chunk]]]:
    """Yield (corpus, source, sentence, chunks) from both corpora (skipping the missing one)."""
    if tanaka and Path(tanaka).exists():
        for source, sentence, chunks in read_tanaka(tanaka, discards):
            yield "tanaka", source, sentence, chunks
    if aozora and Path(aozora).exists():
        for source, sentence, chunks in read_aozora(aozora, discards):
            yield "aozora", source, sentence, chunks


def count(tanaka: Path = TANAKA, aozora: Path = AOZORA) -> tuple[RawCounts, Counter[str], Counter[str]]:
    """First pass: {corpus: Counter((chunk, raw reading, number))}, sentences and discards."""
    raw: RawCounts = {c: Counter() for c in CORPUS}
    sentences: Counter[str]
    discards: Counter[str]
    sentences, discards = Counter(), Counter()
    for corpus, _, _, chunks in sources(tanaka, aozora, discards):
        sentences[corpus] += 1
        raw[corpus].update((t, r, num) for _, _, t, r, num in chunks)
    return raw, sentences, discards


def build(raw: RawCounts) -> tuple[Lexicon, ChunkMap]:
    """Return (lexicon, map) from the raw counts."""
    attested: defaultdict[str, Counter[str]]
    attested = defaultdict(Counter)
    for c in CORPUS:
        for (t, r, num), n in raw[c].items():
            if "ー" not in r and not num:
                attested[t][r] += n
    chunk_map: ChunkMap
    lexicon: Lexicon
    chunk_map, lexicon = {}, defaultdict(lambda: defaultdict(lambda: [0, 0]))
    for k, c in enumerate(CORPUS):
        for key, n in raw[c].items():
            if key not in chunk_map:
                t, r, num = key
                reading = normalize(r, attested[t])
                chunk_map[key] = (t, reading, 0) if reading else None
                if reading and num:
                    whole = num + t
                    seen = [x for x in attested[whole] if x.endswith(reading) and len(x) > len(reading)]
                    if len(seen) == 1:
                        chunk_map[key] = (whole, seen[0], len(num))
            if chunk_map[key]:
                t, reading, _ = chunk_map[key]  # type: ignore[misc]
                lexicon[t][reading][k] += n
    lexicon = {t: {r: v for r, v in sorted(readings.items(), key=lambda x: -sum(x[1]))}
               for t, readings in sorted(lexicon.items())}
    return lexicon, chunk_map


def readings_with(readings: dict[str, list[int]], minimum: int = 1, corpus: str | None = None) -> list[str]:
    """Return the readings of a chunk with at least `minimum` examples (from both corpora or from one)."""
    k = CORPUS.index(corpus) if corpus else None
    return [r for r, v in readings.items() if (v[k] if k is not None else sum(v)) >= minimum]


def ambiguous(lexicon: Lexicon, minimum: int = 1, corpus: str | None = None) -> set[str]:
    """Return chunks with two or more readings with at least `minimum` examples each."""
    return {t for t, readings in lexicon.items() if len(readings_with(readings, minimum, corpus)) >= 2}


def save_lexicon(lexicon: Lexicon, path: Path = LEXICON_PATH) -> None:
    with gzip.open(path, "wt", encoding="utf-8") as f:
        json.dump(lexicon, f, ensure_ascii=False, separators=(",", ":"))


def load_lexicon(path: Path = LEXICON_PATH) -> Lexicon:
    with gzip.open(path, "rt", encoding="utf-8") as f:
        return json.load(f)


def write_examples(chunk_map: ChunkMap, selected: set[str], path: Path = EXAMPLES_PATH, tanaka: Path = TANAKA,
                    aozora: Path = AOZORA, sample: Set[str] = frozenset(), watch: Set[str] = frozenset()
                    ) -> tuple[int, dict[tuple[str, str], list[tuple[str, str, str, int, int]]], Counter[str]]:
    """Second pass: examples for the selected chunks (the ambiguous ones), in compressed TSV."""
    rng = random.Random(SEED)
    seen: Counter[tuple[str, str]]
    reserves: defaultdict[tuple[str, str], list[tuple[str, str, str, int, int]]]
    leaks: Counter[str]
    seen, reserves, rows, leaks = Counter(), defaultdict(list), 0, Counter()
    with gzip.open(path, "wt", encoding="utf-8", newline="\n") as f:
        f.write("corpus\torigen\tfrase\tinicio\tfin\ttrozo\tlectura\n")
        for corpus, source, sentence, chunks in sources(tanaka, aozora):
            if watch and sentence in watch:
                leaks[sentence] += 1
            for i, j, t, r, num in chunks:
                final = chunk_map.get((t, r, num))
                if not final or final[0] not in selected:
                    continue
                t, reading, before = final
                i -= before
                f.write(f"{corpus}\t{source}\t{sentence}\t{i}\t{j}\t{t}\t{reading}\n")
                rows += 1
                if t in sample:
                    key = (t, reading)
                    seen[key] += 1
                    case = (corpus, source, sentence, i, j)
                    if len(reserves[key]) < PER_READING:
                        reserves[key].append(case)
                    else:
                        k = rng.randrange(seen[key])
                        if k < PER_READING:
                            reserves[key][k] = case
    return rows, reserves, leaks


def read_examples(path: Path = EXAMPLES_PATH) -> Iterator[dict[str, Any]]:
    """Yield rows of the examples file as dictionaries (start and end as ints)."""
    with gzip.open(path, "rt", encoding="utf-8") as f:
        header = f.readline().rstrip("\n").split("\t")
        for line in f:
            row: dict[str, Any] = dict(zip(header, line.rstrip("\n").split("\t")))
            row["inicio"], row["fin"] = int(row["inicio"]), int(row["fin"])
            yield row


def _test_module(name: str) -> Any:
    """Load a module from ml/tests/ (which is not a package) by path, without touching sys.path."""
    spec = importlib.util.spec_from_file_location(f"_tests_{name}", ML / "tests" / f"{name}.py")
    if spec is None or spec.loader is None:
        raise ImportError(f"No se encuentra ml/tests/{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def read_texts(path: Path) -> dict[str, list[Any]]:
    """Return {key: [Parrafo]} from a file using the control-text notation (ml/tests/)."""
    read_paragraph = _test_module("benchmark_common").read_paragraph

    out: dict[str, list[Any]]
    out, key = {}, None
    for line in Path(path).read_text(encoding="utf-8").splitlines():
        if line.startswith("## "):
            key = line[3:].split(" · ")[0].strip()
            out[key] = []
        elif key and line.strip():
            out[key].append(read_paragraph(line))
    return out


def reference(texts: dict[str, list[Any]]) -> Counter[tuple[str, str]]:
    """Return Counter((canonical chunk, reading)) of an annotated text: the first reading of 《a|b》; without 《?》."""
    return Counter((canonico(p.text[w.start:w.end]), w.readings[0]) for ps in texts.values() for p in ps
                   for w in p.words if w.readings)


def sentences_of(texts: dict[str, list[Any]]) -> set[str]:
    """Return the sentences of the texts (to check whether any appears in the corpora: leak)."""
    out: set[str] = set()
    for ps in texts.values():
        for p in ps:
            out.update(x for x in re.split(r"(?<=[。！？])", p.text) if len(x) >= 8)
    return out


def coverage(lexicon: Lexicon, words: list[tuple[str, list[str]]]) -> dict[str, int]:
    """Return how many words with kanji the model could decide, per minimum examples per reading."""
    out = {"palabras": len(words), "en el léxico": 0, "referencia entre las candidatas": 0}
    for m in MINIMUMS:
        out[f"≥ 2 lecturas con ≥ {m}"] = 0
    for t, refs in words:
        chunk_readings = lexicon.get(canonico(t))
        if not chunk_readings:
            continue
        out["en el léxico"] += 1
        if refs and any(r in chunk_readings for r in refs):
            out["referencia entre las candidatas"] += 1
        for m in MINIMUMS:
            if len(readings_with(chunk_readings, m)) >= 2:
                out[f"≥ 2 lecturas con ≥ {m}"] += 1
    return out


def annotated_words(texts: dict[str, list[Any]]) -> list[tuple[str, list[str]]]:
    return [(p.text[w.start:w.end], w.readings) for ps in texts.values() for p in ps
            for w in p.words if w.readings]


def unannotated_words(text: str) -> list[tuple[str, list[str]]]:
    """Return the kanji spans of an unannotated text (longer than MeCab words)."""
    return [(m.group(), []) for m in KANJI_SPAN.finditer(text)]


def tanaka_40_words(minimum: int = 10, tanaka: Path = TANAKA) -> tuple[list[str], set[str]]:
    """Return the ambiguous Tanaka words (per dictionary word, with the reading of its kanji and >= `minimum` examples in two or more readings): the "40 words"."""
    per_word: defaultdict[str, Counter[str]]
    chunks: defaultdict[str, set[str]]
    per_word, chunks = defaultdict(Counter), defaultdict(set)
    for hw, r, sentence, i, j in tanaka_examples(tanaka):
        t = tanaka_chunks(hw, r, sentence, i, j)
        if t:
            per_word[hw]["".join(x[3] for x in t)] += 1
            chunks[hw].update(x[2] for x in t)
    words = sorted(hw for hw, c in per_word.items() if sum(v >= minimum for v in c.values()) >= 2)
    return words, set().union(*(chunks[hw] for hw in words))


def _format(n: int) -> str:
    return f"{n:,}".replace(",", ".")


def _bars(raw: RawCounts, chunk_map: ChunkMap) -> Counter[str]:
    """Return how each ー was resolved: by the form seen in the data, by default, or unresolved (examples)."""
    out: Counter[str] = Counter()
    for c in CORPUS:
        for (t, r, num), n in raw[c].items():
            if "ー" not in r:
                continue
            final, forms = chunk_map.get((t, r, num)), variants(r)
            if not final:
                out["sin resolver"] += n
            elif len(forms) == 1:
                out["una sola forma posible (tras あ, い, う)"] += n
            elif any(raw[k].get((t, f, "")) for k in CORPUS for f in forms):
                out["elegida por la forma vista en los datos"] += n
            else:
                out["por defecto, sin datos (え → い, お → う)"] += n
    return out


def report(lexicon: Lexicon, sentences: Counter[str], discards: Counter[str], raw: RawCounts, chunk_map: ChunkMap, rows: int,
            leaks: Counter[str], tanaka40: tuple[list[str], set[str]],
            coverage_texts: dict[str, dict[str, int]]) -> str:
    total_chunks = sum(sum(sum(v) for v in chunk_readings.values()) for chunk_readings in lexicon.values())
    with_long_mark = _bars(raw, chunk_map)
    words40, chunks40 = tanaka40
    numbers: Counter[str]
    joined: Counter[str]
    numbers, joined = Counter(), Counter()
    for (t, r, num), n in raw["aozora"].items():
        if num:
            final = chunk_map.get((t, r, num))
            numbers["unidos" if final and final[2] else "separados"] += n
            if final and final[2]:
                joined[final[0]] += n
    L = [
        "# Léxico de candidatas",
        "",
        "Generado por `ml/candidates.py`. Chunk = trozo 漢字 de Aozora o núcleo de la palabra de Tanaka. "
        "Las cifras cuentan ejemplos (apariciones), no obras.",
        "",
        "## Datos leídos",
        "",
        f"- Frases: Tanaka {_format(sentences['tanaka'])} (solo las que tienen alguna palabra con lectura), "
        f"Aozora {_format(sentences['aozora'])}.",
        f"- Chunks con lectura: {_format(total_chunks)}; trozos distintos: {_format(len(lexicon))}.",
        "- Ejemplos con ー: " + ", ".join(f"{k}: {_format(v)}" for k, v in with_long_mark.most_common()) + ".",
        *(f"- Descartes: {k}: {_format(v)}." for k, v in sorted(discards.items())),
        f"- Aozora, número en kanji (漢数字) + contador: {_format(numbers['unidos'])} unidos en un trozo, "
        f"{_format(numbers['separados'])} con el contador solo. Los más frecuentes: "
        + ", ".join(f"{t} {_format(n)}" for t, n in joined.most_common(10)) + ".",
        f"- Ejemplos escritos (trozos con ≥ 2 lecturas, ≥ 1 ejemplo cada una): {_format(rows)}.",
        f"- Frases de los textos de control o de la noticia que aparecen tal cual en los corpus: "
        f"{sum(leaks.values())}" + (f" ({', '.join(list(leaks)[:5])})" if leaks else "") + ".",
        "",
        "## Chunks con dos o más lecturas",
        "",
        "Por mínimo de ejemplos **por lectura** (al menos dos lecturas lo cumplen). «Nuevos» = no es un "
        f"trozo de ninguna de las {len(words40)} palabras ambiguas de Tanaka (≥ 10 ejemplos por lectura, "
        "contadas por palabra como en `ml/candidate_model.py`; allí salen 40 porque cuenta también los ejemplos escritos "
        "con cifra, como １日, y alinea el okurigana con `readings.split_okurigana`).",
        "",
        "| Mínimo por lectura | Tanaka + Aozora | Nuevos | Solo Tanaka | Solo Aozora | Léxico para la app (KB, sin pesos) |",
        "|---|---|---|---|---|---|",
    ]
    for m in MINIMUMS:
        amb_chunks = ambiguous(lexicon, m)
        app_lexicon = {t: readings_with(lexicon[t], m) for t in sorted(amb_chunks)}
        kb = len(json.dumps(app_lexicon, ensure_ascii=False, separators=(",", ":")).encode()) / 1024
        L.append(f"| ≥ {m} | {_format(len(amb_chunks))} | {_format(len(amb_chunks - chunks40))} | "
                 f"{_format(len(ambiguous(lexicon, m, 'tanaka')))} | {_format(len(ambiguous(lexicon, m, 'aozora')))} | "
                 f"{kb:,.0f} |".replace(",", "."))
    L += ["", f"Palabras de Tanaka (≥ 10 por lectura): {len(words40)}: {' '.join(words40)}", ""]
    ambiguous10 = ambiguous(lexicon, 10)
    top = sorted(ambiguous10, key=lambda t: -sum(sum(v) for v in lexicon[t].values()))[:30]
    L += ["## Los 30 trozos ambiguos más frecuentes (≥ 10 ejemplos en al menos dos lecturas)", "",
          "Lecturas con ≥ 10 ejemplos, como `lectura tanaka/aozora`; «resto» = ejemplos de las demás lecturas.", "",
          "| # | Chunk | Ejemplos | Lecturas | Resto |", "|---|---|---|---|---|"]
    for k, t in enumerate(top, 1):
        chunk_readings = lexicon[t]
        good = readings_with(chunk_readings, 10)
        rest = sum(sum(v) for r, v in chunk_readings.items() if r not in good)
        L.append(f"| {k} | {t} | {_format(sum(sum(v) for v in chunk_readings.values()))} | "
                 + " · ".join(f"{r} {_format(chunk_readings[r][0])}/{_format(chunk_readings[r][1])}" for r in good) + f" | {_format(rest)} |")
    L += ["", "## Cobertura en textos reales", "",
          "En cuántas palabras con kanji podría decidir el modelo: las que tienen dos o más lecturas en el léxico "
          "con ese mínimo de ejemplos por lectura. Textos anotados: cada palabra anotada; «referencia entre las "
          "candidatas» = su lectura correcta está en el léxico. `texto_largo.txt` no está anotado: se cuentan los "
          "tramos de kanji seguidos, que pueden ser más largos que una palabra (cobertura por lo bajo); además, "
          "salvo el primer párrafo, es texto de relleno con kanji sueltos (月, 人, 木…), que casi siempre tienen "
          "varias lecturas: su cobertura no es la de un texto real.", ""]
    columns = ["palabras", "en el léxico", "referencia entre las candidatas"] + [f"≥ 2 lecturas con ≥ {m}" for m in MINIMUMS]
    L += ["| Texto | " + " | ".join(columns) + " |", "|---" * (len(columns) + 1) + "|"]
    for name, cov in coverage_texts.items():
        n = cov["palabras"] or 1
        cells = [_format(cov["palabras"])] + [
            f"{_format(cov[c])} ({cov[c] / n:.0%})" if c != "referencia entre las candidatas" or name != "texto_largo.txt"
            else "—" for c in columns[1:]]
        L.append(f"| {name} | " + " | ".join(cells) + " |")
    return "\n".join(L) + "\n"


def context(sentence: str, i: int, j: int, reading: str, margin: int = 25) -> str:
    return f"{sentence[max(0, i - margin):i]}【{sentence[i:j]}（{reading}）】{sentence[j:j + margin]}"


def sample_md(lexicon: Lexicon, reserves: dict[tuple[str, str], list[tuple[str, str, str, int, int]]],
              selected: list[str]) -> str:
    L = ["# Muestra para revisar", "",
         f"{PER_READING} ejemplos al azar (semilla {SEED}) de cada lectura con ≥ 10 ejemplos de los trozos "
         "ambiguos más frecuentes. Para cada uno: ¿la lectura entre paréntesis es la correcta en esa frase? "
         "Marca los que no lo sean (por ejemplo, con ✗ al principio de la línea).", ""]
    for t in selected:
        chunk_readings = lexicon[t]
        L += [f"## {t}", "", "Lecturas (Tanaka/Aozora): " + " · ".join(
            f"{r} {_format(v[0])}/{_format(v[1])}" for r, v in chunk_readings.items() if sum(v) >= 10), ""]
        for r in readings_with(chunk_readings, 10):
            L += [f"### {t} = {r}", ""]
            for k, (corpus, source, sentence, i, j) in enumerate(reserves.get((t, r), []), 1):
                L.append(f"{k}. [{corpus} · {source}] {context(sentence, i, j, r)}")
            L.append("")
    return "\n".join(L)


def main() -> None:
    print("1/3 contando trozos y lecturas…", flush=True)
    raw, sentences, discards = count()
    lexicon, chunk_map = build(raw)
    save_lexicon(lexicon)
    print(f"   {LEXICON_PATH.name}: {len(lexicon)} trozos, {LEXICON_PATH.stat().st_size / 1e6:.1f} MB", flush=True)

    texts = {}
    for name in ("textos_control_propios.md", "textos_control_prensa.md", "texto_auditoria_noticia.md"):
        if (TEXTS / name).exists():
            texts[name] = read_texts(TEXTS / name)
    watch = set().union(*(sentences_of(t) for t in texts.values())) if texts else set()
    ambiguous10 = ambiguous(lexicon, 10)
    top = sorted(ambiguous10, key=lambda t: -sum(sum(v) for v in lexicon[t].values()))
    selected = top[:10] + [t for t in ("方", "何", "開", "分", "一日", "側", "今日", "人気", "生物", "辛")
                           if t in ambiguous10 and t not in top[:10]]

    print("2/3 escribiendo los ejemplos de los trozos ambiguos…", flush=True)
    rows, reserves, leaks = write_examples(chunk_map, ambiguous(lexicon, 1), sample=set(selected), watch=watch)
    print(f"   {EXAMPLES_PATH.name}: {rows} ejemplos, {EXAMPLES_PATH.stat().st_size / 1e6:.1f} MB", flush=True)

    print("3/3 informe y sample…", flush=True)
    cov = {n: coverage(lexicon, annotated_words(t)) for n, t in texts.items()}
    long_text = ROOT / "tests" / "datos" / "texto_largo.txt"
    if long_text.exists():
        cov["texto_largo.txt"] = coverage(lexicon, unannotated_words(long_text.read_text(encoding="utf-8")))
    REPORT_PATH.write_text(report(lexicon, sentences, discards, raw, chunk_map, rows, leaks, tanaka_40_words(), cov),
                           encoding="utf-8")
    SAMPLE_PATH.write_text(sample_md(lexicon, reserves, selected), encoding="utf-8")
    print(f"   {REPORT_PATH.name} y {SAMPLE_PATH.name}")


if __name__ == "__main__":
    main()
